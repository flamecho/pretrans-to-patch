from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import sys
SKILL_SCRIPT_ROOT = Path(_ptp_config.value('input_69b2e47187'))
sys.path.insert(0, str(SKILL_SCRIPT_ROOT))
from bktr_romfs import Nca, load_keys, pfs0_list, pick_romfs_reader
from _lib.hoshioji_romfs import Romfs
from nca_stream_romfs import SecRomfs, parse_romfs
KEYSET = Path(_ptp_config.value('input_6781575b31'))
EXPECTED_PROGRAM = 'ea5aa8dd08c3c0d812d2dda8fd7e31a5.nca'
EXPECTED_CATALOG = 'Data/StreamingAssets/aa/catalog.bin'
SCRIPT_KEY = re.compile(b'Scripts/(?:EV[0-9_]+|sandbox)')
ASSET_FILES = {'Data/Managed/Metadata/global-metadata.dat', 'Data/StreamingAssets/aa/catalog.bin', 'Data/StreamingAssets/aa/catalog.hash', 'Data/StreamingAssets/aa/settings.json', 'Data/StreamingAssets/aa/AddressablesLink/link.xml', 'Data/StreamingAssets/aa/Switch/localization-locales_assets_all.bundle', 'Data/resources.assets', 'Data/resources.assets.resS', 'Data/globalgamemanagers', 'Data/globalgamemanagers.assets', 'Data/globalgamemanagers.assets.resS'}

def _safe_output(root: Path, member: str) -> Path:
    relative = PurePosixPath(member)
    if relative.is_absolute() or any((part in ('', '.', '..') for part in relative.parts)):
        raise ValueError(f'Unsafe RomFS path: {member!r}')
    destination = root.joinpath(*relative.parts).resolve()
    if root.resolve() not in destination.parents:
        raise ValueError(f'RomFS path escapes output: {member!r}')
    return destination

def _extract(root: Path, virtual_romfs, member: str, entry: tuple[int, int]) -> dict:
    offset, size = entry
    payload = virtual_romfs.read(offset, size)
    if len(payload) != size:
        raise EOFError(f'Short read for {member}: {len(payload)} != {size}')
    destination = _safe_output(root, member)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    return {'path': member, 'size': size, 'sha256': hashlib.sha256(payload).hexdigest()}

def _script_bundle_map(catalog: bytes) -> dict[str, set[str]]:
    bundles: defaultdict[str, set[str]] = defaultdict(set)

    def read_u32(offset: int) -> int:
        if offset < 0 or offset + 4 > len(catalog):
            raise ValueError(f'Catalog offset outside bounds: {offset}')
        return struct.unpack_from('<I', catalog, offset)[0]
    for match in SCRIPT_KEY.finditer(catalog):
        start = match.start()
        key_size = read_u32(start - 4)
        key_end = start + key_size
        if key_size > 128 or key_end > len(catalog):
            continue
        key = catalog[start:key_end].decode('ascii')
        if not re.fullmatch('Scripts/(?:EV[0-9_]+|sandbox)', key):
            continue
        dependency = start - 12
        if read_u32(dependency - 4) != 8:
            raise ValueError(f'Unexpected script catalog dependency: {key}')
        reference = read_u32(dependency)
        bundle_start = read_u32(reference)
        if read_u32(bundle_start - 4) != 39:
            raise ValueError(f'Unexpected script bundle catalog string: {key}')
        bundle = catalog[bundle_start:bundle_start + 39].decode('ascii')
        if not re.fullmatch('[0-9a-f]{32}\\.bundle', bundle):
            raise ValueError(f'Unexpected bundle name for {key}: {bundle!r}')
        bundles[bundle].add(key)
    if len(bundles) != 40 or sum(map(len, bundles.values())) != 40:
        raise ValueError(f'Unexpected script bundle inventory: {len(bundles)} bundles')
    return dict(bundles)

def _addressable_bundle_map(catalog: bytes) -> dict[str, set[str]]:

    def read_u32(offset: int) -> int | None:
        if 0 <= offset <= len(catalog) - 4:
            return struct.unpack_from('<I', catalog, offset)[0]
        return None
    result: defaultdict[str, set[str]] = defaultdict(set)
    for match in re.finditer(b'[\\x20-\\x7e]{3,}', catalog):
        key_start = match.start()
        key_size = read_u32(key_start - 4)
        if key_size is None or not 1 <= key_size <= 128 or read_u32(key_start - 16) != 8:
            continue
        if key_start + key_size > len(catalog):
            continue
        try:
            key = catalog[key_start:key_start + key_size].decode('ascii')
        except UnicodeDecodeError:
            continue
        reference = read_u32(key_start - 12)
        primary = read_u32(reference) if reference is not None else None
        bundle_size = read_u32(primary - 4) if primary is not None else None
        if primary is None or bundle_size is None or (not 1 <= bundle_size <= 128):
            continue
        if primary + bundle_size > len(catalog):
            continue
        try:
            bundle_name = catalog[primary:primary + bundle_size].decode('ascii')
        except UnicodeDecodeError:
            continue
        if re.fullmatch('[0-9a-f]{32}\\.bundle', bundle_name):
            result[key].add(bundle_name)
    required = {'Scripts/EV00_01', 'Dialogue', 'TMProBubble', 'TMProFullscreen', 'TMProWide', 'CharaName.asset'}
    missing = required - result.keys()
    if missing:
        raise ValueError(f'Required Addressable entries missing from catalog: {sorted(missing)}')
    if any((len(names) != 1 for names in result.values())):
        raise ValueError('Addressable key resolved to multiple bundles')
    return dict(result)

def extract(source: Path, output: Path) -> dict:
    source = source.resolve()
    output = output.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f'Refusing to reuse non-empty extraction stage: {output}')
    output.mkdir(parents=True, exist_ok=True)
    keys = load_keys(str(KEYSET))
    package_entries = pfs0_list(str(source))
    program_name, program_offset, program_size = max(package_entries, key=lambda item: item[2])
    if Path(program_name).name.lower() != EXPECTED_PROGRAM:
        raise ValueError(f'Unexpected Program NCA: {program_name}')
    ticket_name, ticket_offset, ticket_size = next((item for item in package_entries if item[0].endswith('.tik')))
    with source.open('rb') as package:
        package.seek(ticket_offset)
        ticket = package.read(ticket_size)
    if len(ticket) != ticket_size or ticket[672:688].hex().lower() != '010090802801a0000000000000000016':
        raise ValueError('Input ticket Title ID does not match the expected game')
    ticket_path = output / 'source.tik'
    ticket_path.write_bytes(ticket)
    nca = Nca(str(source), keys, str(ticket_path), off=program_offset, size=program_size)
    with nca.f:
        romfs_section, = [index for index, header in enumerate(nca.fsh) if header[8:12] == b'IVFC']
        reader = pick_romfs_reader(nca, romfs_section)
        fs_header = nca.fsh[romfs_section]
        levels = [struct.unpack_from('<QQI', fs_header, 24 + index * 24) for index in range(6)]
        verified = Romfs(reader.read, levels, fs_header[200:232])

        class VerifiedReader:

            def read(self, section: int, offset: int, length: int) -> bytes:
                if section != romfs_section:
                    raise ValueError(f'Unexpected section request: {section}')
                return verified.read(offset - levels[-1][0], length)
        verified_reader = VerifiedReader()
        verified_reader.levels = {romfs_section: (b'IVFC', levels, struct.unpack_from('<QQ', fs_header, 376))}
        virtual_romfs = SecRomfs(verified_reader, romfs_section)
        files, _ = parse_romfs(virtual_romfs)
        romfs = {name: (offset, size) for name, offset, size in files}
        if EXPECTED_CATALOG not in romfs:
            raise ValueError('Addressables catalog is missing')
        catalog = virtual_romfs.read(*romfs[EXPECTED_CATALOG])
        script_bundles = _script_bundle_map(catalog)
        addressable_bundles = _addressable_bundle_map(catalog)
        bundle_members = {PurePosixPath(name).name: (name, (offset, size)) for name, offset, size in files if name.endswith('.bundle')}
        missing_bundles = sorted(set(script_bundles) - set(bundle_members))
        if missing_bundles:
            raise ValueError(f'Script bundles missing from RomFS: {missing_bundles}')
        extracted_assets = []
        for name in sorted(ASSET_FILES):
            if name not in romfs:
                continue
            extracted_assets.append(_extract(output / 'source_assets', virtual_romfs, name, romfs[name]))
        for name in sorted(romfs):
            if name.startswith('Data/level') or name.startswith('Data/sharedassets'):
                extracted_assets.append(_extract(output / 'source_assets', virtual_romfs, name, romfs[name]))
        extracted_scripts = []
        script_root = output / 'verified_scripts'
        for bundle_name, script_ids in sorted(script_bundles.items()):
            member, entry = bundle_members[bundle_name]
            proof = _extract(script_root, virtual_romfs, bundle_name, entry)
            proof['romfs_path'] = member
            proof['scripts'] = sorted(script_ids)
            extracted_scripts.append(proof)
        extracted_addressables = []
        addressable_root = output / 'verified_addressables'
        all_addressable_bundle_names = sorted({name for names in addressable_bundles.values() for name in names})
        for bundle_name in all_addressable_bundle_names:
            member, entry = bundle_members[bundle_name]
            proof = _extract(addressable_root, virtual_romfs, bundle_name, entry)
            proof['romfs_path'] = member
            proof['keys'] = sorted((key for key, names in addressable_bundles.items() if bundle_name in names))
            extracted_addressables.append(proof)
        result = {'source': str(source), 'source_size': source.stat().st_size, 'title_id': '010090802801A000', 'program_nca': program_name, 'program_nca_offset': program_offset, 'program_nca_size': program_size, 'ticket': ticket_name, 'romfs_section': romfs_section, 'verified_ivfc_blocks': len(verified.checked), 'romfs_files': len(files), 'script_bundle_count': len(extracted_scripts), 'addressable_key_count': len(addressable_bundles), 'addressable_bundle_count': len(extracted_addressables), 'script_ids': sorted((script_id for values in script_bundles.values() for script_id in values)), 'source_assets': extracted_assets, 'script_bundles': extracted_scripts, 'addressable_bundles': extracted_addressables}
    (output / 'unpack_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    inventory = [{'path': name, 'offset': offset, 'size': size} for name, offset, size in files]
    (output / 'romfs_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=1), encoding='utf-8')
    return result

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = extract(args.source, args.output)
    print(json.dumps({key: result[key] for key in ('title_id', 'program_nca', 'program_nca_size', 'verified_ivfc_blocks', 'romfs_files', 'script_bundle_count', 'addressable_key_count', 'addressable_bundle_count')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
