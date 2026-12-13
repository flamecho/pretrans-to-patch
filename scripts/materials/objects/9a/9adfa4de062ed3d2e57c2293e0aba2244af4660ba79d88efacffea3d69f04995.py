"""Package changed game-relative files for manual Vita3K app-directory overlay."""
from __future__ import annotations
import argparse
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath
EXPECTED_FILES = {'cmp.psarc', 'patch01.psarc', 'system/ctitle.csv', 'font/FOT-AnitoStd-M.otf'}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def build(overlay: Path, title_id: str, output: Path) -> dict[str, object]:
    overlay = overlay.resolve(strict=True)
    output = output.resolve()
    if not overlay.is_dir() or overlay.name != title_id:
        raise ValueError(f'overlay must be the {title_id} directory')
    if output.exists():
        raise FileExistsError(f'refusing to overwrite an existing release: {output}')
    files = sorted((path for path in overlay.rglob('*') if path.is_file()), key=lambda path: path.relative_to(overlay).as_posix())
    names = [path.relative_to(overlay).as_posix() for path in files]
    if set(names) != EXPECTED_FILES or len(names) != len(EXPECTED_FILES):
        raise ValueError(f'unexpected overlay member list: {names!r}')
    if any((path.is_symlink() for path in files)):
        raise ValueError('symlinks are not allowed in the overlay')
    payloads = {name: path.read_bytes() for name, path in zip(names, files)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payloads.items()):
            member = PurePosixPath(name)
            if member.is_absolute() or '..' in member.parts:
                raise ValueError(f'unsafe ZIP path: {name}')
            archive.writestr(member.as_posix(), data)
    with zipfile.ZipFile(output) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f'ZIP CRC failure: {bad_member}')
        packaged_names = archive.namelist()
        if len(packaged_names) != len(set(packaged_names)) or set(packaged_names) != EXPECTED_FILES:
            raise ValueError('ZIP root paths do not match the expected Vita3K overlay')
        if any((archive.read(name) != payloads[name] for name in EXPECTED_FILES)):
            raise ValueError('ZIP payload readback mismatch')
    report: dict[str, object] = {'platform': 'Vita3K manual app-directory overlay', 'title_id': title_id, 'runtime_tested': False, 'install_path': f'ux0:/app/{title_id}/', 'archive': {'path': str(output), 'bytes': output.stat().st_size, 'sha256': sha256(output.read_bytes()), 'files': {name: {'bytes': len(data), 'sha256': sha256(data)} for name, data in sorted(payloads.items())}}}
    report_path = output.with_suffix('.manifest.json')
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report['manifest_path'] = str(report_path)
    return report

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overlay', type=Path, required=True, help='rePatch/<TITLE_ID> directory with changed game-relative files')
    parser.add_argument('--title-id', required=True)
    parser.add_argument('--output', type=Path, required=True, help='new, non-existing output ZIP')
    args = parser.parse_args()
    print(json.dumps(build(args.overlay, args.title_id, args.output), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
