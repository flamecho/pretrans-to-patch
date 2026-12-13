from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / _ptp_config.value('input_8a88670af2') / 'pydeps'))
sys.path.insert(0, str(ROOT / 'tools'))
import UnityPy
from sins_kaleido_patch import patch_binary_catalog
TITLE_ID = '010090802801A000'
FONT_FAMILY = 'LXGW WenKai'
FONT_PATH = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
SOURCE_DATA = ROOT / _ptp_config.value('input_e7a14420e1') / 'source_assets' / 'Data'
PACKAGE_ROOT = Path(_ptp_config.value('input_28f95d273e'))
BASE_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.1_Atmosphere.zip'
OUTPUT_PACKAGE = PACKAGE_ROOT / '[NS-JP]sins of KALEIDO_简体中文补丁_v1.2_Atmosphere.zip'
STAGE = ROOT / _ptp_config.value('input_6a781ba97f')
ROMFS_PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
BUNDLE_ROOT = 'Data/StreamingAssets/aa/Switch/'
FONT_SYNC_FIELDS = ('m_FaceInfo', 'm_CharacterTable', 'm_GlyphTable', 'm_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasTextureIndex', 'm_AtlasPopulationMode', 'm_IsMultiAtlasTexturesEnabled', 'm_FontFeatureTable')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def safe_member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or (not path.parts) or (':' in path.parts[0]):
        raise ValueError(f'Unsafe package member path: {name}')
    return path

def find_summary(archive: zipfile.ZipFile, names: list[str]) -> tuple[str, dict]:
    candidates = []
    for name in names:
        if not name.lower().endswith('.json'):
            continue
        try:
            value = json.loads(archive.read(name).decode('utf-8-sig'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if value.get('title_id') == TITLE_ID and 'payload_sha256' in value:
            candidates.append((name, value))
    if len(candidates) != 1:
        raise ValueError(f'Expected one patch summary, found {len(candidates)}')
    return candidates[0]

def patch_native_fonts(data: bytes, label: str, font_data: bytes) -> tuple[bytes, list[dict]]:
    env = UnityPy.load(data)
    changes = []
    for obj in env.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        original_data = bytes(tree.get('m_FontData') or b'')
        if not original_data:
            continue
        original_names = list(tree.get('m_FontNames') or [])
        if original_data == font_data and original_names == [FONT_FAMILY]:
            continue
        tree['m_FontData'] = font_data
        tree['m_FontNames'] = [FONT_FAMILY]
        obj.save_typetree(tree)
        changes.append({'asset_file': label, 'path_id': obj.path_id, 'asset_name': tree.get('m_Name', ''), 'previous_font_names': original_names, 'previous_font_bytes': len(original_data), 'font_family': FONT_FAMILY, 'font_bytes': len(font_data), 'font_sha256': sha256(font_data)})
    if not changes:
        return (data, changes)
    packed = next(iter(env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    readback = {}
    for obj in checked.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        if tree.get('m_FontData'):
            readback[obj.path_id] = (bytes(tree['m_FontData']), list(tree.get('m_FontNames') or []))
    for change in changes:
        current = readback.get(change['path_id'])
        if current != (font_data, [FONT_FAMILY]):
            raise ValueError(f"Native font failed readback in {label}: {change['asset_name']}")
    return (packed, changes)

def sync_external_sdf(duplicated_data: bytes, provider_data: bytes) -> tuple[bytes, dict]:
    duplicate_env = UnityPy.load(duplicated_data)
    provider_env = UnityPy.load(provider_data)
    target_candidates = []
    provider_candidates = []
    for obj in duplicate_env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        atlas = tree.get('m_AtlasTextures', [])
        if tree.get('m_Name') == 'SourceHanSerifJP-Bold SDF' and 'm_CharacterTable' in tree and atlas and (atlas[int(tree.get('m_AtlasTextureIndex', 0))].get('m_FileID') != 0):
            target_candidates.append((obj, tree))
    for obj in provider_env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if tree.get('m_Name') == 'SourceHanSerifJP-Bold SDF' and 'm_CharacterTable' in tree and (tree.get('m_FaceInfo', {}).get('m_FamilyName') == FONT_FAMILY):
            provider_candidates.append((obj, tree))
    if len(target_candidates) != 1 or len(provider_candidates) != 1:
        raise ValueError('Expected one external Source Han font copy and one patched provider')
    target_obj, target_tree = target_candidates[0]
    provider_obj, provider_tree = provider_candidates[0]
    if target_obj.path_id != provider_obj.path_id:
        raise ValueError('External font copy and provider path IDs do not match')
    external_atlas = deepcopy(target_tree['m_AtlasTextures'])
    external_ref = external_atlas[int(target_tree.get('m_AtlasTextureIndex', 0))]
    if external_ref.get('m_PathID') != provider_tree['m_AtlasTextures'][int(provider_tree.get('m_AtlasTextureIndex', 0))].get('m_PathID'):
        raise ValueError('External atlas reference does not match patched provider')
    for field in FONT_SYNC_FIELDS:
        if field in provider_tree:
            target_tree[field] = deepcopy(provider_tree[field])
    target_tree['m_AtlasTextures'] = external_atlas
    target_obj.save_typetree(target_tree)
    packed = next(iter(duplicate_env.files.values())).save(packer='original')
    checked = UnityPy.load(packed)
    checked_fonts = []
    for obj in checked.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if obj.path_id == target_obj.path_id and tree.get('m_Name') == 'SourceHanSerifJP-Bold SDF':
            checked_fonts.append(tree)
    if len(checked_fonts) != 1 or checked_fonts[0]['m_FaceInfo']['m_FamilyName'] != FONT_FAMILY or checked_fonts[0]['m_AtlasTextures'] != external_atlas or (checked_fonts[0]['m_CharacterTable'] != provider_tree['m_CharacterTable']) or (checked_fonts[0]['m_GlyphTable'] != provider_tree['m_GlyphTable']):
        raise ValueError('External Source Han font copy failed provider synchronization')
    return (packed, {'bundle': 'f9d31e422018fd73a8aeb2371a5e6b07.bundle', 'path_id': target_obj.path_id, 'provider_bundle': '6b0a5c7b06edbc9883e352c0b6cef589.bundle', 'provider_path_id': provider_obj.path_id, 'external_atlas': external_ref, 'family': FONT_FAMILY, 'point_size': checked_fonts[0]['m_FaceInfo']['m_PointSize'], 'style': checked_fonts[0]['m_FaceInfo']['m_StyleName'], 'characters': len(checked_fonts[0]['m_CharacterTable'])})

def scan_font_inventory(archive: zipfile.ZipFile, members: list[str], payloads: dict[str, bytes]) -> dict:
    native = []
    sdf = []
    for name in members:
        if not (name.endswith('.assets') or name.endswith('.bundle')):
            continue
        if name.startswith(ROMFS_PREFIX):
            data = payloads.get(name)
            if data is None:
                data = archive.read(name)
        else:
            continue
        env = UnityPy.load(data)
        for obj in env.objects:
            if obj.type.name == 'Font':
                tree = obj.read_typetree()
                if tree.get('m_FontData'):
                    native.append({'member': name[len(ROMFS_PREFIX):], 'path_id': obj.path_id, 'name': tree.get('m_Name', ''), 'family': list(tree.get('m_FontNames') or [])})
            elif obj.type.name == 'MonoBehaviour':
                try:
                    tree = obj.read_typetree()
                except Exception:
                    continue
                if 'm_CharacterTable' in tree and 'm_FaceInfo' in tree:
                    sdf.append({'member': name[len(ROMFS_PREFIX):], 'path_id': obj.path_id, 'name': tree.get('m_Name', ''), 'family': tree['m_FaceInfo'].get('m_FamilyName'), 'style': tree['m_FaceInfo'].get('m_StyleName'), 'point_size': tree['m_FaceInfo'].get('m_PointSize'), 'external_atlas': any((item.get('m_FileID', 0) != 0 for item in tree.get('m_AtlasTextures', [])))})
    return {'native_fonts': native, 'sdf_fonts': sdf}

def build() -> dict:
    if not FONT_PATH.is_file():
        raise FileNotFoundError(FONT_PATH)
    if not BASE_PACKAGE.is_file():
        raise FileNotFoundError(BASE_PACKAGE)
    if OUTPUT_PACKAGE.exists():
        raise FileExistsError(f'Refusing to overwrite package: {OUTPUT_PACKAGE}')
    if STAGE.exists():
        raise FileExistsError(f'Refusing to reuse existing stage: {STAGE}')
    STAGE.mkdir(parents=True)
    font_data = FONT_PATH.read_bytes()
    replacements: dict[str, bytes] = {}
    added_payloads: dict[str, bytes] = {}
    native_changes = []
    shared_asset_changes = []
    with zipfile.ZipFile(BASE_PACKAGE, 'r') as source:
        members = [item.filename for item in source.infolist()]
        if len(members) != len(set(members)):
            raise ValueError('The v1.1 package contains duplicate paths')
        for name in members:
            safe_member_path(name)
        summary_name, summary = find_summary(source, members)
        if summary.get('patch_version') != 'v1.1':
            raise ValueError('The base package is not v1.1')
        expected = dict(summary['payload_sha256'])
        for relative, expected_hash in expected.items():
            member = ROMFS_PREFIX + relative
            if member not in members:
                raise ValueError(f'Base package is missing payload: {relative}')
            if sha256(source.read(member)) != expected_hash:
                raise ValueError(f'Base payload hash mismatch: {relative}')
        resources_relative = 'Data/resources.assets'
        resources_member = ROMFS_PREFIX + resources_relative
        resources_data, changes = patch_native_fonts(source.read(resources_member), resources_relative, font_data)
        if not any((item['asset_name'] == 'PerfectDOSVGA437' for item in changes)):
            raise ValueError('Expected embedded fallback font was not replaced')
        replacements[resources_member] = resources_data
        native_changes.extend(changes)
        source_font_assets = sorted(SOURCE_DATA.glob('sharedassets*.assets'))
        for source_path in source_font_assets:
            original_data = source_path.read_bytes()
            patched_data, changes = patch_native_fonts(original_data, f'Data/{source_path.name}', font_data)
            if not changes:
                continue
            relative = f'Data/{source_path.name}'
            member = ROMFS_PREFIX + relative
            if member in members:
                old_data = source.read(member)
                if sha256(old_data) != sha256(original_data):
                    raise ValueError(f'Base shared asset differs from extracted source: {relative}')
                replacements[member] = patched_data
            else:
                added_payloads[relative] = patched_data
            shared_asset_changes.extend(changes)
        bundle_names = {'f9d31e422018fd73a8aeb2371a5e6b07.bundle', '6b0a5c7b06edbc9883e352c0b6cef589.bundle'}
        bundle_members = {Path(name).name: name for name in members if name.startswith(ROMFS_PREFIX + BUNDLE_ROOT) and name.lower().endswith('.bundle')}
        if not bundle_names.issubset(bundle_members):
            raise ValueError('Base package is missing the external SDF/provider bundles')
        external_member = bundle_members['f9d31e422018fd73a8aeb2371a5e6b07.bundle']
        provider_member = bundle_members['6b0a5c7b06edbc9883e352c0b6cef589.bundle']
        synced_bundle, external_sync = sync_external_sdf(source.read(external_member), source.read(provider_member))
        replacements[external_member] = synced_bundle
        old_external_bundle = source.read(external_member)
        catalog_member = next((name for name in members if name.endswith('/Data/StreamingAssets/aa/catalog.bin')), None)
        if catalog_member is None:
            raise ValueError('Base package has no Addressables catalog')
        catalog, catalog_proof = patch_binary_catalog(source.read(catalog_member), {'f9d31e422018fd73a8aeb2371a5e6b07.bundle': synced_bundle}, {'f9d31e422018fd73a8aeb2371a5e6b07.bundle': old_external_bundle})
        replacements[catalog_member] = catalog
        all_payload_bytes = dict(replacements)
        for relative, data in added_payloads.items():
            all_payload_bytes[ROMFS_PREFIX + relative] = data
        inventory = scan_font_inventory(source, members, all_payload_bytes)
        bad_native = [item for item in inventory['native_fonts'] if item['family'] != [FONT_FAMILY]]
        bad_sdf = [item for item in inventory['sdf_fonts'] if item['family'] != FONT_FAMILY]
        if bad_native or bad_sdf:
            raise ValueError(f'Font family verification failed: native={bad_native}, sdf={bad_sdf}')
        payload_hashes = dict(expected)
        payload_sizes = dict(summary.get('payload_sizes', {}))
        for full_member, data in replacements.items():
            if not full_member.startswith(ROMFS_PREFIX):
                continue
            relative = full_member[len(ROMFS_PREFIX):]
            payload_hashes[relative] = sha256(data)
            payload_sizes[relative] = len(data)
        for relative, data in added_payloads.items():
            payload_hashes[relative] = sha256(data)
            payload_sizes[relative] = len(data)
        summary['patch_version'] = 'v1.2'
        summary['runtime_tested'] = False
        summary['font_quality_v1_2'] = {'source_font': str(FONT_PATH), 'source_font_sha256': sha256(font_data), 'font_family': FONT_FAMILY, 'native_font_assets_replaced': native_changes + shared_asset_changes, 'external_sdf_copy_synchronized': external_sync, 'static_font_inventory': inventory, 'addressable_catalog_updates': catalog_proof, 'addressable_bundle_scan': {'source_bundle_count': 81, 'font_bundles_in_patch': sorted((item['member'].split('/')[-1] for item in inventory['native_fonts'] + inventory['sdf_fonts'] if item['member'].endswith('.bundle')))}, 'runtime_tested': False}
        summary['payload_sha256'] = payload_hashes
        summary['payload_sizes'] = payload_sizes
        replacements[summary_name] = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        instruction_names = [name for name in members if '/' not in name and name.lower().endswith('.txt')]
        if len(instruction_names) != 1:
            raise ValueError(f'Expected one root instructions file, found {instruction_names}')
        instructions_name = instruction_names[0]
        instructions = source.read(instructions_name).decode('utf-8-sig')
        instructions = instructions.replace('v1.1', 'v1.2')
        instructions += _ptp_config.value('text_data_ac51410485')
        replacements[instructions_name] = instructions.encode('utf-8')
        added_members = {ROMFS_PREFIX + relative: data for relative, data in added_payloads.items()}
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', allowZip64=True, compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
            for item in source.infolist():
                data = replacements.pop(item.filename, None)
                if data is None:
                    data = source.read(item.filename)
                output.writestr(item, data)
            if replacements:
                raise ValueError(f'Unwritten replacements: {sorted(replacements)}')
            for name, data in sorted(added_members.items()):
                output.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(OUTPUT_PACKAGE, 'r') as check:
        if check.testzip() is not None:
            raise ValueError('Output package CRC verification failed')
        final_members = [item.filename for item in check.infolist()]
        if len(final_members) != len(set(final_members)):
            raise ValueError('Output package contains duplicate paths')
        for name in final_members:
            safe_member_path(name)
        final_summary_name, final_summary = find_summary(check, final_members)
        if final_summary.get('patch_version') != 'v1.2':
            raise ValueError('Output package version readback failed')
        for relative, expected_hash in final_summary['payload_sha256'].items():
            member = ROMFS_PREFIX + relative
            if member not in final_members or sha256(check.read(member)) != expected_hash:
                raise ValueError(f'Output payload hash mismatch: {relative}')
        final_inventory = scan_font_inventory(check, final_members, {})
        if any((item['family'] != [FONT_FAMILY] for item in final_inventory['native_fonts'])):
            raise ValueError('Final package has a non-LXGW native font')
        if any((item['family'] != FONT_FAMILY for item in final_inventory['sdf_fonts'])):
            raise ValueError('Final package has a non-LXGW TMP SDF font')
    report = {'output_package': str(OUTPUT_PACKAGE), 'package_sha256': sha256(OUTPUT_PACKAGE.read_bytes()), 'package_bytes': OUTPUT_PACKAGE.stat().st_size, 'font_family': FONT_FAMILY, 'native_font_assets_replaced': native_changes + shared_asset_changes, 'native_font_asset_count': len(final_inventory['native_fonts']), 'static_sdf_font_asset_count': len(final_inventory['sdf_fonts']), 'external_sdf_copy_synchronized': external_sync, 'catalog_updates': catalog_proof, 'payloads_checked': len(final_summary['payload_sha256']), 'runtime_tested': False}
    (STAGE / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report
if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False, indent=2))
