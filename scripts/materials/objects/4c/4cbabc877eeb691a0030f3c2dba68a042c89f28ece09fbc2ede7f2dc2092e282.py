from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_dcbe626b82') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
import build_sins_font_quality_v0_9 as font_builder
from patch_sins_lxgw_dialogue_font import load_required_codepoints
from sins_kaleido_patch import patch_binary_catalog
ORIGINAL_SDF_ATLAS = font_builder.sdf_atlas
TITLE_ID = '010090802801A000'
PACKAGE_ROOT = Path(_ptp_config.value('input_dc1c6eb7a6'))
BASE_PACKAGE_GLOB = '*sins of KALEIDO*v1.0*Atmosphere.zip'
OUTPUT_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.1_Atmosphere.zip'
STAGE = ROOT / _ptp_config.value('input_47e0f04389')
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
RASTER_POINT_SIZE = 60
SDF_SUPERSAMPLE = 4
DIALOGUE_FONT_BUNDLES = {'1bd4cc161e4fe79a54b3edc29f51d33b.bundle', '1dc4dc37bb5380f6dd8c3c2fd0f404bf.bundle', '439d3a7881318cf6bd77bb8fac69fdca.bundle', 'de518b64bd13744e7fd4984fbcff42af.bundle'}
SUMMARY_ROOT = ROOT / _ptp_config.value('input_81979ba7cd')
TRANSLATION_ROOT = Path(_ptp_config.value('input_f537079ca1'))

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def find_one(paths: list[Path], label: str) -> Path:
    if len(paths) != 1:
        raise FileNotFoundError(f'Expected one {label}, found {paths}')
    return paths[0]

def safe_member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or (not path.parts) or (':' in path.parts[0]):
        raise ValueError(f'Unsafe package member path: {name}')
    return path

def supersampled_sdf_atlas(codes, font_path, point_size, pad, bold, existing_codes, width=4096):
    return ORIGINAL_SDF_ATLAS(codes, font_path, point_size, pad, bold, existing_codes, width=width, supersample=SDF_SUPERSAMPLE)

def build() -> dict:
    if STAGE.exists():
        raise FileExistsError(f'Refusing to reuse existing stage: {STAGE}')
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {OUTPUT_PACKAGE}')
    base_package = find_one(list(PACKAGE_ROOT.glob(BASE_PACKAGE_GLOB)), 'v1.0 patch package')
    translation_archive = find_one(list(TRANSLATION_ROOT.glob('*sins of KALEIDO*.zip')), 'translation archive')
    summary_path = find_one(list(SUMMARY_ROOT.glob('*.json')), 'translation build summary')
    required_codes, translated_rows = load_required_codepoints(translation_archive, summary_path)
    supported_codes, family = font_builder.font_codes(font_builder.FONT_PATH)
    missing = sorted(required_codes - supported_codes)
    if missing:
        sample = ', '.join((f'U+{code:04X}' for code in missing[:24]))
        raise ValueError(f'{family} lacks required translated glyphs: {sample}')
    font_data = font_builder.FONT_PATH.read_bytes()
    font_builder.RASTER_POINT_SIZE = RASTER_POINT_SIZE
    font_builder.sdf_atlas = supersampled_sdf_atlas
    replacements = {}
    original_bundles = {}
    native_font_results = []
    static_font_results = []
    skipped_external_font_results = []
    glyph_cache = {}
    STAGE.mkdir(parents=True)
    rebuilt_dir = STAGE / 'rebuilt_bundles'
    rebuilt_dir.mkdir()
    with zipfile.ZipFile(base_package, 'r') as source:
        members = source.infolist()
        names = [item.filename for item in members]
        if len(names) != len(set(names)):
            raise ValueError('The v1.0 package contains duplicate paths')
        for name in names:
            safe_member_path(name)
        summaries = []
        for name in names:
            if not name.lower().endswith('.json'):
                continue
            try:
                value = json.loads(source.read(name).decode('utf-8-sig'))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if value.get('title_id') == TITLE_ID and 'payload_sha256' in value:
                summaries.append((name, value))
        summary_name, summary = summaries[0] if len(summaries) == 1 else (None, None)
        if summary is None or summary.get('patch_version') != 'v1.0':
            raise ValueError('The base package does not have a unique v1.0 summary')
        expected_payloads = dict(summary['payload_sha256'])
        rebuilt_payloads = {}
        for relative in sorted(expected_payloads):
            bundle_name = Path(relative).name
            if bundle_name not in DIALOGUE_FONT_BUNDLES:
                continue
            if not relative.startswith('Data/StreamingAssets/aa/Switch/') or not relative.endswith('.bundle'):
                continue
            member = ROMFS_PREFIX + relative
            old_data = source.read(member)
            if sha256(old_data) != expected_payloads[relative]:
                raise ValueError(f'v1.0 payload hash mismatch before rebuild: {relative}')
            packed, native_fonts, static_fonts, skipped_fonts = font_builder.patch_unity_file(old_data, bundle_name, font_data, supported_codes, required_codes, glyph_cache)
            if not static_fonts or not any((item['asset'] == 'Roboto-Regular SDF' for item in static_fonts)):
                raise ValueError(f'Dialogue SDF was not rebuilt: {bundle_name}')
            original_bundles[bundle_name] = old_data
            replacements[member] = packed
            rebuilt_payloads[relative] = packed
            native_font_results.extend(({'bundle': bundle_name, **result} for result in native_fonts))
            static_font_results.extend(static_fonts)
            skipped_external_font_results.extend(skipped_fonts)
            (rebuilt_dir / bundle_name).write_bytes(packed)
        if set((Path(item).name for item in rebuilt_payloads)) != DIALOGUE_FONT_BUNDLES:
            raise ValueError(f'Not all dialogue font bundles were rebuilt: {sorted((Path(item).name for item in rebuilt_payloads))}')
        catalog_member = next((name for name in names if name.endswith('/Data/StreamingAssets/aa/catalog.bin')), None)
        if catalog_member is None:
            raise ValueError('The v1.0 package has no Addressables catalog')
        catalog, catalog_proof = patch_binary_catalog(source.read(catalog_member), rebuilt_payloads, original_bundles)
        replacements[catalog_member] = catalog
        previous_font_info = summary['font_quality_rebuild']
        previous_static_fonts = previous_font_info['static_fonts']
        rebuilt_by_key = {(item['bundle'], item['asset']): item for item in static_font_results}
        merged_static_fonts = []
        for item in previous_static_fonts:
            key = (item.get('bundle'), item.get('asset'))
            if key in rebuilt_by_key:
                merged_static_fonts.append(rebuilt_by_key.pop(key))
            else:
                merged_static_fonts.append(item)
        if rebuilt_by_key:
            raise ValueError(f'Unexpected rebuilt dialogue fonts: {sorted(rebuilt_by_key)}')
        rebuilt_native_by_key = {(item['bundle'], item['path_id']): item for item in native_font_results}
        merged_native_fonts = []
        for item in previous_font_info.get('native_fonts', []):
            key = (item.get('bundle'), item.get('path_id'))
            if key in rebuilt_native_by_key:
                merged_native_fonts.append(rebuilt_native_by_key.pop(key))
            else:
                merged_native_fonts.append(item)
        if rebuilt_native_by_key:
            raise ValueError(f'Unexpected rebuilt native fonts: {sorted(rebuilt_native_by_key)}')
        summary['patch_version'] = 'v1.1'
        summary['runtime_tested'] = False
        previous_font_info.update({'raster_point_size': RASTER_POINT_SIZE, 'translation_database_rows': translated_rows, 'native_font_objects': len(merged_native_fonts), 'static_font_assets': len(merged_static_fonts), 'static_fonts': merged_static_fonts, 'native_fonts': merged_native_fonts, 'skipped_external_atlas_fonts': previous_font_info.get('skipped_external_atlas_fonts', []) + skipped_external_font_results, 'runtime_tested': False})
        summary['font_quality_v1_1'] = {'change': 'Re-rasterized the TMP dialogue/nameplate SDF atlases with 4x supersampling while preserving their original cell geometry.', 'source_font_family': family, 'raster_point_size': RASTER_POINT_SIZE, 'supersample': SDF_SUPERSAMPLE, 'rebuilt_bundles': sorted((Path(relative).name for relative in rebuilt_payloads)), 'catalog_updates': catalog_proof, 'runtime_tested': False}
        payload_hashes = dict(expected_payloads)
        payload_sizes = dict(summary.get('payload_sizes', {}))
        for relative, data in rebuilt_payloads.items():
            payload_hashes[relative] = sha256(data)
            payload_sizes[relative] = len(data)
        payload_hashes['Data/StreamingAssets/aa/catalog.bin'] = sha256(catalog)
        payload_sizes['Data/StreamingAssets/aa/catalog.bin'] = len(catalog)
        summary['payload_sha256'] = payload_hashes
        summary['payload_sizes'] = payload_sizes
        replacements[summary_name] = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        instruction_names = [name for name in names if '/' not in name and name.lower().endswith('.txt')]
        instruction_name = find_one([Path(name) for name in instruction_names], 'package instructions').as_posix()
        instructions = source.read(instruction_name).decode('utf-8-sig')
        instructions = instructions.replace('v1.0', 'v1.1')
        instructions += _ptp_config.value('text_data_8d5be32cf1')
        replacements[instruction_name] = instructions.encode('utf-8')
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', allowZip64=True) as output:
            for item in members:
                data = replacements.pop(item.filename, None)
                if data is None:
                    data = source.read(item.filename)
                output.writestr(item, data)
            if replacements:
                raise ValueError(f'Unwritten package members: {sorted(replacements)}')
    with zipfile.ZipFile(OUTPUT_PACKAGE, 'r') as check:
        if check.testzip() is not None:
            raise ValueError('Output package ZIP CRC verification failed')
        names = [item.filename for item in check.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('Output package contains duplicate paths')
        for name in names:
            safe_member_path(name)
        final_summary = json.loads(check.read(summary_name).decode('utf-8-sig'))
        if final_summary.get('patch_version') != 'v1.1':
            raise ValueError('Output summary version failed readback')
        for relative, expected in final_summary['payload_sha256'].items():
            data = check.read(ROMFS_PREFIX + relative)
            if sha256(data) != expected:
                raise ValueError(f'Payload hash mismatch: {relative}')
    report = {'output_package': str(OUTPUT_PACKAGE), 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'font_family': family, 'raster_point_size': RASTER_POINT_SIZE, 'supersample': SDF_SUPERSAMPLE, 'required_translated_codepoints': len(required_codes), 'rebuilt_static_fonts': len(static_font_results), 'rebuilt_bundles': len(rebuilt_payloads), 'catalog_updates': len(catalog_proof), 'payloads_checked': len(final_summary['payload_sha256']), 'runtime_tested': False}
    (STAGE / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
