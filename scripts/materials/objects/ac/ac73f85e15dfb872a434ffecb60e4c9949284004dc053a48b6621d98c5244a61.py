from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path
import struct
sys.path.insert(0, _ptp_config.value('input_23237c7272'))
sys.path.insert(0, _ptp_config.value('input_7c2d87fff8'))
from cpk import CPK
from bws_ffu_font import read_uf
WORK = Path(__file__).resolve().parent
NS_PATCH_DIR = Path(_ptp_config.value('input_a8012e71b3'))
GAME_DIR = Path(_ptp_config.value('input_1a1897d0ba'))
OUTPUT = WORK / 'font_asset_inventory.json'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def stats(label: str, name: str, data: bytes) -> dict:
    result = {'label': label, 'member': name, 'bytes': len(data), 'sha256': sha(data), 'magic': data[:2].decode('ascii', 'replace')}
    try:
        font = read_uf(data)
    except Exception as error:
        result['parse_error'] = f'{type(error).__name__}: {error}'
        return result
    endian = '<' if data[:2] == b'UF' else '>'
    ranges, = struct.unpack_from(endian + 'H', data, 2)
    result.update(glyph_count=len(font.glyphs), mapping_count=len(font.mapping), range_count=ranges, cell_heights=sorted({g[1] for g in font.glyphs}), width_distribution=dict(sorted(Counter((g[0] for g in font.glyphs)).items())), palette_bytes=len(font.prefix), footer_bytes=len(font.footer), native_round_trip=__import__('bws_ffu_font').write_uf(font) == data)
    return result

def extract_cpk_fonts(label: str, cpk_path: Path, out_dir: Path) -> list[dict]:
    archive = CPK(str(cpk_path))
    results = []
    try:
        fonts = [entry for entry in archive.entries if entry['name'].lower().endswith(('.ffu', '.uf'))]
        for entry in fonts:
            raw = archive.raw(entry)
            assert len(raw) == entry['ExtractSize']
            dst = out_dir / f"{label}_{Path(entry['name']).name}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            results.append(stats(label, entry['name'], raw))
            results[-1]['saved_to'] = str(dst)
    finally:
        archive.f.close()
    return results

def main() -> None:
    source_xci, = [path for path in GAME_DIR.glob('*BLACK WOLVES SAGA*.xci') if path.is_file()]
    patch_zip, = [path for path in NS_PATCH_DIR.glob('*BLACK WOLVES SAGA*.zip') if path.is_file()]
    source_system = WORK / 'resources' / 'CONTENTS' / 'SYSTEM.cpk'
    assert source_system.is_file(), source_system
    package_dir = WORK / 'current_patch'
    package_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(patch_zip) as z:
        bad = z.testzip()
        assert bad is None, bad
        names = z.namelist()
        data_names = [n for n in names if n.lower().endswith('/contents/data.cpk') or n.lower() == 'contents/data.cpk']
        system_names = [n for n in names if n.lower().endswith('/contents/system.cpk') or n.lower() == 'contents/system.cpk']
        assert len(data_names) == len(system_names) == 1, (data_names, system_names, names)
        current_data = package_dir / 'DATA.cpk'
        current_system = package_dir / 'SYSTEM.cpk'
        current_data.write_bytes(z.read(data_names[0]))
        current_system.write_bytes(z.read(system_names[0]))
        docs = [n for n in names if n.lower().endswith(('.json', '.txt', '.md'))]
        overview = {'source_xci': str(source_xci), 'source_xci_bytes': source_xci.stat().st_size, 'source_xci_sha256': sha_file(source_xci), 'current_patch_zip': str(patch_zip), 'current_patch_zip_bytes': patch_zip.stat().st_size, 'current_patch_zip_sha256': sha_file(patch_zip), 'current_patch_members': names, 'current_patch_docs': docs, 'patch_data_cpk_member': data_names[0], 'patch_system_cpk_member': system_names[0], 'patch_data_cpk_bytes': current_data.stat().st_size, 'patch_system_cpk_bytes': current_system.stat().st_size}
    fonts_dir = WORK / 'font_assets'
    results = []
    results.extend(extract_cpk_fonts('original', source_system, fonts_dir))
    results.extend(extract_cpk_fonts('current_patch', current_system, fonts_dir))
    overview['fonts'] = results
    OUTPUT.write_text(json.dumps(overview, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(overview, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
