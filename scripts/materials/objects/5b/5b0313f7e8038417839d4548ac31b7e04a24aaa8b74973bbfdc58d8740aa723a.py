from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_385282c5fc') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
from sins_kaleido_patch import patch_binary_catalog
TITLE_ID = '010090802801A000'
BUNDLE_NAME = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
ZIP_ROOT = Path(_ptp_config.value('input_7daeb6e487'))
BASE_PACKAGE_GLOB = '*sins of KALEIDO*v0.7*.zip'
OUTPUT_PACKAGE = ZIP_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v0.8_Atmosphere.zip'
PATCH_DIR = ROOT / _ptp_config.value('input_54c1b18995')
FONT_REPORT_PATH = PATCH_DIR / 'font_fix_report.json'
SOURCE_BUNDLE = ROOT / _ptp_config.value('input_385282c5fc') / 'opened_bundles' / BUNDLE_NAME
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
BUNDLE_MEMBER = ROMFS_PREFIX + f'Data/StreamingAssets/aa/Switch/{BUNDLE_NAME}'
CATALOG_MEMBER_SUFFIX = '/Data/StreamingAssets/aa/catalog.bin'
SUMMARY_SUFFIX = '构建摘要.json'
INSTALL_SUFFIX = '安装说明.txt'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def find_one(paths: list[Path], label: str) -> Path:
    if len(paths) != 1:
        raise FileNotFoundError(f'Expected one {label}, found {paths}')
    return paths[0]

def build() -> dict:
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {OUTPUT_PACKAGE}')
    base_package = find_one(list(ZIP_ROOT.glob(BASE_PACKAGE_GLOB)), 'v0.7 patch package')
    font_report = json.loads(FONT_REPORT_PATH.read_text(encoding='utf-8'))
    original_bundle = SOURCE_BUNDLE.read_bytes()
    patched_bundle = (PATCH_DIR / BUNDLE_NAME).read_bytes()
    if sha256(original_bundle) != font_report['source_bundle_sha256']:
        raise ValueError('The source runtime font bundle does not match the recorded input')
    if sha256(patched_bundle) != font_report['output_bundle_sha256']:
        raise ValueError('The patched runtime font bundle does not match its report')
    with zipfile.ZipFile(base_package, 'r') as source:
        names = [item.filename for item in source.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('The base package contains duplicate member paths')
        catalog_member = next((name for name in names if name.endswith(CATALOG_MEMBER_SUFFIX)), None)
        summary_member = next((name for name in names if name.endswith(SUMMARY_SUFFIX)), None)
        install_member = next((name for name in names if name.endswith(INSTALL_SUFFIX)), None)
        if not catalog_member or not summary_member or (not install_member):
            raise ValueError('The base package is missing its catalog, summary, or instructions')
        if BUNDLE_MEMBER in names:
            raise ValueError(f'The target font bundle unexpectedly exists in v0.7: {BUNDLE_MEMBER}')
        catalog, catalog_proof = patch_binary_catalog(source.read(catalog_member), {BUNDLE_NAME: patched_bundle}, {BUNDLE_NAME: original_bundle})
        if len(catalog_proof) != 1 or catalog_proof[0]['bundle'] != BUNDLE_NAME:
            raise ValueError(f'Unexpected catalog repair proof: {catalog_proof}')
        summary = json.loads(source.read(summary_member).decode('utf-8-sig'))
        summary['patch_version'] = 'v0.8'
        summary['runtime_tested'] = False
        summary['runtime_dialogue_font_patch'] = {'bundle': BUNDLE_NAME, 'source_bundle_sha256': font_report['source_bundle_sha256'], 'target_bundle_sha256': font_report['output_bundle_sha256'], 'font_source': font_report['font_source'], 'font_family': font_report['font_family'], 'font_source_sha256': font_report['font_source_sha256'], 'runtime_consumers': font_report['runtime_consumers'], 'translated_visible_codepoints_checked': font_report['required_visible_codepoints'], 'added_translated_characters_per_font': font_report['fonts'][0]['added_translated_characters'], 'fonts': font_report['fonts'], 'catalog': catalog_proof[0], 'runtime_tested': False}
        payload_hashes = summary.setdefault('payload_sha256', {})
        payload_sizes = summary.setdefault('payload_sizes', {})
        relative_bundle = f'Data/StreamingAssets/aa/Switch/{BUNDLE_NAME}'
        relative_catalog = 'Data/StreamingAssets/aa/catalog.bin'
        payload_hashes[relative_bundle] = sha256(patched_bundle)
        payload_sizes[relative_bundle] = len(patched_bundle)
        payload_hashes[relative_catalog] = sha256(catalog)
        payload_sizes[relative_catalog] = len(catalog)
        addressables = summary.setdefault('addressables', {})
        addressables.setdefault('catalog', []).append(catalog_proof[0])
        instructions = f"[NS-JP] sins of KALEIDO 塔巡りし因果の魔女 简体中文补丁 v0.8\nTitle ID：{TITLE_ID}{_ptp_config.value('text_data_67f64e87ca')}".encode('utf-8')
        summary_bytes = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        replacements = {catalog_member: catalog, summary_member: summary_bytes, install_member: instructions}
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', allowZip64=True) as output:
            for item in source.infolist():
                data = replacements.pop(item.filename, None)
                if data is None:
                    data = source.read(item.filename)
                output.writestr(item, data)
            if replacements:
                raise ValueError(f'Unwritten replacements: {sorted(replacements)}')
            output.writestr(BUNDLE_MEMBER, patched_bundle, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    with zipfile.ZipFile(OUTPUT_PACKAGE, 'r') as check:
        if check.testzip() is not None:
            raise ValueError('Package ZIP CRC verification failed')
        check_names = [item.filename for item in check.infolist()]
        if len(check_names) != len(set(check_names)):
            raise ValueError('The output package contains duplicate member paths')
        if BUNDLE_MEMBER not in check_names:
            raise ValueError('The actual runtime dialogue bundle is missing from the package')
        final_summary = json.loads(check.read(summary_member).decode('utf-8-sig'))
        if final_summary['patch_version'] != 'v0.8':
            raise ValueError('Patch summary version did not update')
        for relative, expected_hash in final_summary['payload_sha256'].items():
            member = ROMFS_PREFIX + relative
            if member not in check_names or sha256(check.read(member)) != expected_hash:
                raise ValueError(f'Payload manifest mismatch: {relative}')
    return {'output_package': str(OUTPUT_PACKAGE), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'runtime_font_bundle': BUNDLE_MEMBER, 'runtime_font_sha256': sha256(patched_bundle), 'catalog_sha256': sha256(catalog), 'payloads_checked': len(final_summary['payload_sha256']), 'catalog_repair': catalog_proof[0], 'runtime_tested': False}
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
