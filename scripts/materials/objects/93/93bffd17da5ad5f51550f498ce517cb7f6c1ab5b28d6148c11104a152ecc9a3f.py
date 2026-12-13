from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_720d0aa938') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
from sins_kaleido_patch import patch_binary_catalog
TITLE_ID = '010090802801A000'
PACKAGE_ROOT = Path(_ptp_config.value('input_153033992c'))
BASE_PACKAGE_GLOB = '*sins of KALEIDO*v0.9*Atmosphere.zip'
OUTPUT_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.0_Atmosphere.zip'
STAGE = ROOT / _ptp_config.value('input_2fcbb7120d')
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
TARGET_BUNDLE = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
OLD_FONT_NAME = 'SourceHanSerifJP-Bold SDF'
NEW_FONT_NAME = 'LXGW WenKai-Bold SDF'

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

def patch_bundle(data: bytes) -> tuple[bytes, dict]:
    env = UnityPy.load(data)
    fonts = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' in tree and 'm_FaceInfo' in tree:
            fonts[tree.get('m_Name')] = (obj, tree)
    old_font = fonts.get(OLD_FONT_NAME)
    new_font = fonts.get(NEW_FONT_NAME)
    if old_font is None or new_font is None:
        raise ValueError(f'Expected both {OLD_FONT_NAME} and {NEW_FONT_NAME}')
    old_font_obj, old_font_tree = old_font
    new_font_obj, new_font_tree = new_font
    new_font_ref = {'m_FileID': 0, 'm_PathID': new_font_obj.path_id}
    new_material_ref = dict(new_font_tree['m_Material'])
    if new_material_ref.get('m_FileID') != 0:
        raise ValueError('The LXGW bold material is not local to its bundle')
    new_material = old_font_obj.assets_file.objects.get(new_material_ref['m_PathID'])
    if new_material is None or new_material.type.name != 'Material':
        raise ValueError('The LXGW bold material is missing')
    changed = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        font_ref = tree.get('m_fontAsset')
        if not isinstance(font_ref, dict) or font_ref.get('m_FileID') != 0 or font_ref.get('m_PathID') != old_font_obj.path_id:
            continue
        old_material_ref = tree.get('m_sharedMaterial')
        if not isinstance(old_material_ref, dict) or old_material_ref.get('m_FileID') != 2:
            raise ValueError(f'Unexpected shared material reference for consumer {obj.path_id}')
        tree['m_fontAsset'] = dict(new_font_ref)
        tree['m_sharedMaterial'] = dict(new_material_ref)
        for field in ('m_fontMaterial', 'm_Material'):
            pointer = tree.get(field)
            if isinstance(pointer, dict) and pointer.get('m_FileID') == 2 and (pointer.get('m_PathID') == old_material_ref.get('m_PathID')):
                tree[field] = dict(new_material_ref)
        for field in ('m_fontMaterials', 'm_fontSharedMaterials'):
            values = tree.get(field)
            if isinstance(values, list):
                tree[field] = [dict(new_material_ref) if isinstance(value, dict) and value.get('m_FileID') == 2 and (value.get('m_PathID') == old_material_ref.get('m_PathID')) else value for value in values]
        obj.save_typetree(tree)
        changed.append({'path_id': obj.path_id, 'object_name': tree.get('m_Name'), 'text': tree.get('m_text', ''), 'font_size': tree.get('m_fontSize'), 'old_font_path_id': old_font_obj.path_id, 'new_font_path_id': new_font_obj.path_id, 'old_material': old_material_ref, 'new_material': new_material_ref})
    if not changed:
        raise ValueError('No Source Han font consumers were found')
    packed = next(iter(env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    checked_fonts = {}
    for obj in checked.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' in tree:
            checked_fonts[tree.get('m_Name')] = obj
    if checked_fonts.get(NEW_FONT_NAME) is None or checked_fonts[NEW_FONT_NAME].path_id != new_font_obj.path_id:
        raise ValueError('LXGW bold font failed bundle readback')
    for result in changed:
        obj = next((item for item in checked.objects if item.path_id == result['path_id']), None)
        if obj is None or obj.type.name != 'MonoBehaviour':
            raise ValueError(f"Consumer missing after readback: {result['path_id']}")
        tree = obj.read_typetree()
        if tree.get('m_fontAsset') != new_font_ref:
            raise ValueError(f"Font pointer readback failed: {result['path_id']}")
        if tree.get('m_sharedMaterial') != new_material_ref:
            raise ValueError(f"Material pointer readback failed: {result['path_id']}")
    return (packed, {'bundle': TARGET_BUNDLE, 'source_had_external_atlas': old_font_tree['m_AtlasTextures'][0]['m_FileID'] != 0, 'source_font': OLD_FONT_NAME, 'target_font': NEW_FONT_NAME, 'target_font_family': new_font_tree['m_FaceInfo']['m_FamilyName'], 'target_font_style': new_font_tree['m_FaceInfo']['m_StyleName'], 'target_font_path_id': new_font_obj.path_id, 'target_material': new_material_ref, 'consumers': changed})

def build() -> dict:
    if STAGE.exists():
        raise FileExistsError(f'Refusing to reuse existing stage: {STAGE}')
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {OUTPUT_PACKAGE}')
    base_package = find_one(list(PACKAGE_ROOT.glob(BASE_PACKAGE_GLOB)), 'v0.9 package')
    STAGE.mkdir(parents=True)
    replacements = {}
    source_bundle_by_name = {}
    with zipfile.ZipFile(base_package, 'r') as source:
        names = [item.filename for item in source.infolist()]
        if len(names) != len(set(names)):
            raise ValueError('The v0.9 package contains duplicate paths')
        for name in names:
            safe_member_path(name)
        summary_candidates = []
        for name in names:
            if not name.lower().endswith('.json'):
                continue
            try:
                candidate = json.loads(source.read(name).decode('utf-8-sig'))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if candidate.get('title_id') == TITLE_ID and 'payload_sha256' in candidate:
                summary_candidates.append((name, candidate))
        summary_name, summary = (find_one([Path(name) for name, _ in summary_candidates], 'build summary').as_posix(), None)
        summary = next((value for name, value in summary_candidates if name == summary_name))
        if summary.get('patch_version') != 'v0.9':
            raise ValueError('Selected base package is not v0.9')
        bundle_relative = f'Data/StreamingAssets/aa/Switch/{TARGET_BUNDLE}'
        bundle_member = ROMFS_PREFIX + bundle_relative
        if bundle_member not in names:
            raise ValueError(f'Target bundle is missing: {bundle_relative}')
        old_bundle = source.read(bundle_member)
        new_bundle, consumer_fix = patch_bundle(old_bundle)
        source_bundle_by_name[TARGET_BUNDLE] = old_bundle
        replacements[bundle_member] = new_bundle
        catalog_member = next((name for name in names if name.endswith('/Data/StreamingAssets/aa/catalog.bin')), None)
        if catalog_member is None:
            raise ValueError('The v0.9 package has no Addressables catalog')
        catalog, catalog_proof = patch_binary_catalog(source.read(catalog_member), {bundle_relative: new_bundle}, source_bundle_by_name)
        replacements[catalog_member] = catalog
        summary['patch_version'] = 'v1.0'
        summary['runtime_tested'] = False
        summary['font_consumer_fix'] = {'reason': 'Log and Menu TMP components referenced a Source Han SDF font with an external atlas, so the previous atlas rebuild did not update their font table/material consumers.', 'font_family': 'LXGW WenKai', 'consumer_remap': consumer_fix, 'catalog_updates': catalog_proof, 'runtime_tested': False}
        old_hashes = dict(summary['payload_sha256'])
        old_sizes = dict(summary.get('payload_sizes', {}))
        old_hashes[bundle_relative] = sha256(new_bundle)
        old_hashes['Data/StreamingAssets/aa/catalog.bin'] = sha256(catalog)
        old_sizes[bundle_relative] = len(new_bundle)
        old_sizes['Data/StreamingAssets/aa/catalog.bin'] = len(catalog)
        summary['payload_sha256'] = old_hashes
        summary['payload_sizes'] = old_sizes
        replacements[summary_name] = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        instruction_names = [name for name in names if '/' not in name and name.lower().endswith('.txt')]
        instruction_name = find_one([Path(name) for name in instruction_names], 'package instructions').as_posix()
        instructions = source.read(instruction_name).decode('utf-8-sig')
        instructions = instructions.replace('v0.9', 'v1.0')
        instructions += _ptp_config.value('text_data_bf50b0d8d8')
        replacements[instruction_name] = instructions.encode('utf-8')
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', allowZip64=True) as output:
            for item in source.infolist():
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
        if final_summary.get('patch_version') != 'v1.0':
            raise ValueError('Output summary version failed readback')
        for relative, expected in final_summary['payload_sha256'].items():
            data = check.read(ROMFS_PREFIX + relative)
            if sha256(data) != expected:
                raise ValueError(f'Payload hash failed: {relative}')
    report = {'output_package': str(OUTPUT_PACKAGE), 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'font_family': 'LXGW WenKai', 'remapped_consumers': len(consumer_fix['consumers']), 'catalog_updates': len(catalog_proof), 'payloads_checked': len(final_summary['payload_sha256']), 'runtime_tested': False}
    (STAGE / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
