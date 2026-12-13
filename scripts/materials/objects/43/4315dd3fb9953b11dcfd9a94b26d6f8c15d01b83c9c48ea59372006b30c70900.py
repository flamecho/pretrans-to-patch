"""Build a Vita3K-installable GP archive from a rePatch overlay."""
from __future__ import annotations
import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path, PurePosixPath

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sfo_fields(data: bytes) -> tuple[dict[str, tuple[int, int, bytes]], int]:
    if len(data) < 20:
        raise ValueError('truncated param.sfo')
    magic, version, key_start, data_start, count = struct.unpack_from('<4sIIII', data)
    if magic != b'\x00PSF' or version not in {257, 258}:
        raise ValueError('unsupported param.sfo header')
    entries_end = 20 + count * 16
    if entries_end > len(data) or key_start < entries_end or data_start < key_start or (data_start > len(data)):
        raise ValueError('invalid param.sfo table bounds')
    fields: dict[str, tuple[int, int, bytes]] = {}
    for index in range(count):
        key_offset, _format, value_length, _maximum_length, value_offset = struct.unpack_from('<HHIII', data, 20 + index * 16)
        key_position = key_start + key_offset
        if key_position >= data_start:
            raise ValueError('param.sfo key offset outside key table')
        key_end = data.find(b'\x00', key_position, data_start)
        if key_end < 0:
            raise ValueError('unterminated param.sfo key')
        value_position = data_start + value_offset
        value_end = value_position + value_length
        if value_position < data_start or value_end > len(data):
            raise ValueError('param.sfo value offset outside data table')
        name = data[key_position:key_end].decode('ascii')
        if name in fields:
            raise ValueError(f'duplicate param.sfo field: {name}')
        fields[name] = (value_position, value_length, data[value_position:value_end])
    return (fields, data_start)

def patch_sfo(original: bytes, title_id: str) -> tuple[bytes, dict[str, str]]:
    fields, _ = sfo_fields(original)
    if 'CATEGORY' not in fields or 'TITLE_ID' not in fields:
        raise ValueError('param.sfo is missing CATEGORY or TITLE_ID')
    category_offset, category_length, category_raw = fields['CATEGORY']
    actual_category = category_raw.rstrip(b'\x00').decode('ascii')
    actual_title_id = fields['TITLE_ID'][2].rstrip(b'\x00').decode('ascii')
    if actual_title_id != title_id:
        raise ValueError(f'param.sfo title ID {actual_title_id!r} does not match {title_id!r}')
    if actual_category not in {'gd', 'gp'}:
        raise ValueError(f'cannot convert SFO category {actual_category!r} to a Vita3K patch')
    patched = bytearray(original)
    if actual_category == 'gd':
        if category_length != 3 or category_raw != b'gd\x00':
            raise ValueError('unexpected CATEGORY string width')
        patched[category_offset:category_offset + category_length] = b'gp\x00'
    verified_fields, _ = sfo_fields(bytes(patched))
    if verified_fields['CATEGORY'][2].rstrip(b'\x00') != b'gp':
        raise ValueError('patched SFO CATEGORY did not read back as gp')
    return (bytes(patched), {'source_category': actual_category, 'package_category': 'gp', 'title_id': actual_title_id})

def safe_member(relative: Path) -> str:
    member = PurePosixPath(relative.as_posix())
    if member.is_absolute() or not member.parts or any((part in {'', '.', '..'} for part in member.parts)):
        raise ValueError(f'unsafe overlay path: {relative}')
    return member.as_posix()

def build(overlay: Path, base_sfo_path: Path, title_id: str, output: Path, eboot_path: Path | None=None) -> dict[str, object]:
    overlay = overlay.resolve(strict=True)
    base_sfo_path = base_sfo_path.resolve(strict=True)
    if eboot_path is not None:
        eboot_path = eboot_path.resolve(strict=True)
    output = output.resolve()
    if not overlay.is_dir():
        raise ValueError(f'overlay is not a directory: {overlay}')
    if overlay.name != title_id:
        raise ValueError(f'overlay directory must be named {title_id}')
    if output.exists():
        raise FileExistsError(f'refusing to overwrite an existing release: {output}')
    source_sfo = base_sfo_path.read_bytes()
    patched_sfo, sfo_info = patch_sfo(source_sfo, title_id)
    files = sorted((path for path in overlay.rglob('*') if path.is_file()), key=lambda path: path.relative_to(overlay).as_posix())
    if not files:
        raise ValueError('overlay contains no files')
    payloads: dict[str, bytes] = {f'{title_id}/sce_sys/param.sfo': patched_sfo}
    if eboot_path is not None:
        if not eboot_path.is_file():
            raise ValueError(f'eboot is not a file: {eboot_path}')
        payloads[f'{title_id}/eboot.bin'] = eboot_path.read_bytes()
    for path in files:
        if path.is_symlink():
            raise ValueError(f'symlink is not allowed in overlay: {path}')
        relative = safe_member(path.relative_to(overlay))
        member = f'{title_id}/{relative}'
        if member in payloads:
            raise ValueError(f'duplicate package path: {member}')
        payloads[member] = path.read_bytes()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for member, data in sorted(payloads.items()):
            archive.writestr(member, data)
    with zipfile.ZipFile(output) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f'ZIP CRC failure: {bad_member}')
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(payloads):
            raise ValueError('ZIP path list does not match the expected patch payloads')
        readback_sfo, _ = sfo_fields(archive.read(f'{title_id}/sce_sys/param.sfo'))
        if readback_sfo['CATEGORY'][2].rstrip(b'\x00') != b'gp':
            raise ValueError('packaged param.sfo is not a GP patch')
        readback = {member: sha256(archive.read(member)) for member in names}
        if any((readback[member] != sha256(data) for member, data in payloads.items())):
            raise ValueError('package payload hash mismatch')
    report: dict[str, object] = {'platform': 'PS Vita / Vita3K archive install', 'patch_format': 'Vita3K-installable ZIP containing a GP-category title tree', 'title_id': title_id, 'runtime_tested': False, 'install_path': f'ux0:/patch/{title_id}/', 'sfo': {**sfo_info, 'source_path': str(base_sfo_path), 'source_sha256': sha256(source_sfo), 'packaged_sha256': sha256(patched_sfo)}, 'eboot': None if eboot_path is None else {'source_path': str(eboot_path), 'sha256': sha256(eboot_path.read_bytes())}, 'archive': {'path': str(output), 'bytes': output.stat().st_size, 'sha256': sha256(output.read_bytes()), 'members': readback}}
    report_path = output.with_suffix('.manifest.json')
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report['manifest_path'] = str(report_path)
    return report

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overlay', type=Path, required=True, help='rePatch/<TITLE_ID> directory containing changed game-relative files')
    parser.add_argument('--base-sfo', type=Path, required=True, help="original game's sce_sys/param.sfo")
    parser.add_argument('--title-id', required=True)
    parser.add_argument('--eboot', type=Path, help='optional matching original/update eboot.bin for package layouts requiring it')
    parser.add_argument('--output', type=Path, required=True, help='new, non-existing Vita3K-installable ZIP path')
    args = parser.parse_args()
    report = build(args.overlay, args.base_sfo, args.title_id, args.output, args.eboot)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
