"""Compare shipped Unity resources with retained originals; never launch a game."""
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
import gc
import hashlib
import json
from pathlib import Path
import zipfile
import UnityPy
ROOT = Path(_ptp_config.value('input_456986ad05'))
WORK = ROOT / 'hardware_startup_audit_2026-12-05'
PACKAGE = Path(_ptp_config.value('input_f54b801907'))
EXPECTED_SHA = '08f5c1fc3d7beb5d1b5b3d35fcd3dbc5bb59ff84c7152a1a1fab5b4a2934dd3f'
PREFIX = 'atmosphere/contents/010090802801A000/romfs/'
PROGRESS = Path(_ptp_config.value('input_059e974183'))
TEXTURE_FIELDS = ['m_Name', 'm_Width', 'm_Height', 'm_TextureFormat', 'm_CompleteImageSize', 'm_MipCount', 'm_IsReadable', 'm_IsPreProcessed', 'm_PlatformBlob', 'm_StreamData', 'm_StreamingMipmaps', 'm_TextureDimension', 'm_ImageCount']
CONFIG_TYPES = {'GraphicsSettings', 'QualitySettings', 'PlayerSettings', 'BuildSettings', 'RuntimeInitializeOnLoadManager'}

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def simplify(value):
    if isinstance(value, bytes):
        return {'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(), 'hex': value.hex() if len(value) <= 96 else None}
    if isinstance(value, list):
        if len(value) <= 96 and all((isinstance(v, int) and 0 <= v <= 255 for v in value)):
            return simplify(bytes(value))
        return [simplify(v) for v in value]
    if isinstance(value, dict):
        return {k: simplify(v) for k, v in value.items()}
    return value

def objects(env):
    all_objects = list(env.objects)
    serialized = {id(obj.assets_file) for obj in all_objects}
    if len(serialized) == 1:
        return {('single', obj.path_id): obj for obj in all_objects}
    return {(str(obj.assets_file.name).replace('\\', '/').split('/')[-1], obj.path_id): obj for obj in all_objects}

def main():
    assert sha(PACKAGE) == EXPECTED_SHA
    summary = json.loads((ROOT / 'source_unpack/unpack_summary.json').read_text(encoding='utf-8'))
    expected = {entry['path']: entry for entry in summary['source_assets']}
    expected.update({entry['romfs_path']: entry for entry in summary['addressable_bundles'] + summary['script_bundles']})
    directories = [ROOT / 'source_unpack' / name for name in ['verified_font_bundles', 'verified_addressables', 'verified_external_owners', 'verified_scripts']]
    report = {'package': str(PACKAGE), 'package_sha256': EXPECTED_SHA, 'runtime_tested': False, 'resource_files': [], 'textures': [], 'fonts': [], 'changed_engine_configuration_objects': [], 'parse_errors': [], 'missing_sources': []}
    payload = WORK / 'payload'
    assert not payload.exists(), 'Inspect an existing extracted payload before retrying'
    payload.mkdir()
    last_progress = datetime.now()
    with zipfile.ZipFile(PACKAGE) as package:
        members = [name for name in package.namelist() if name.startswith(PREFIX)]
        for number, name in enumerate(members, 1):
            relative = name[len(PREFIX):]
            assert '..' not in Path(relative).parts and (not Path(relative).is_absolute())
            output = payload / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            with package.open(name) as source, output.open('xb') as target:
                while (block := source.read(1024 * 1024)):
                    target.write(block)
            original = ROOT / 'source_unpack/source_assets' / relative
            if not original.is_file():
                matches = [folder / Path(relative).name for folder in directories if (folder / Path(relative).name).is_file()]
                original = next((path for path in matches if relative not in expected or sha(path) == expected[relative]['sha256']), None)
            if original is None or not original.is_file():
                report['missing_sources'].append(relative)
                continue
            if relative in expected:
                assert sha(original) == expected[relative]['sha256'], original
            if relative.endswith(('.dat', '.bin', '.hash')):
                continue
            item = {'path': relative, 'source': str(original), 'source_bytes': original.stat().st_size, 'patched_bytes': output.stat().st_size}
            try:
                source_env = UnityPy.load(str(original))
                patched_env = UnityPy.load(str(output))
                old, new = (objects(source_env), objects(patched_env))
                item['object_sets_equal'] = set(old) == set(new)
                item['source_objects'] = len(old)
                item['patched_objects'] = len(new)
                changes = Counter()
                item['serialized_platforms'] = sorted({str(obj.assets_file.target_platform) for obj in new.values()})
                item['source_platforms'] = sorted({str(obj.assets_file.target_platform) for obj in old.values()})
                for key, obj in new.items():
                    source_obj = old.get(key)
                    changed = source_obj is None or source_obj.get_raw_data() != obj.get_raw_data()
                    kind = obj.type.name
                    if changed:
                        changes[kind] += 1
                    if kind in CONFIG_TYPES and changed:
                        report['changed_engine_configuration_objects'].append({'path': relative, 'object': key, 'type': kind, 'source': simplify(source_obj.read_typetree()) if source_obj else None, 'patched': simplify(obj.read_typetree())})
                    if kind == 'Texture2D':
                        tree = obj.read_typetree()
                        old_tree = source_obj.read_typetree() if source_obj else {}
                        texture = {'path': relative, 'object': key, 'changed': changed, 'source': simplify({field: old_tree.get(field) for field in TEXTURE_FIELDS}), 'patched': simplify({field: tree.get(field) for field in TEXTURE_FIELDS})}
                        texture['changed_contract_fields'] = [field for field in TEXTURE_FIELDS if field != 'm_Name' and old_tree.get(field) != tree.get(field)]
                        report['textures'].append(texture)
                    elif kind == 'Font' and changed:
                        tree = obj.read_typetree()
                        old_tree = source_obj.read_typetree() if source_obj else {}
                        report['fonts'].append({'path': relative, 'object': key, 'name': tree.get('m_Name'), 'source_embedded_font_bytes': len(old_tree.get('m_FontData', [])), 'patched_embedded_font_bytes': len(tree.get('m_FontData', []))})
                item['changed_object_types'] = dict(changes)
                del old, new, source_env, patched_env
                gc.collect()
            except Exception as error:
                report['parse_errors'].append({'path': relative, 'error': repr(error)})
            report['resource_files'].append(item)
            if number % 10 == 0:
                print(f'Audited {number}/{len(members)} RomFS files', flush=True)
            if (datetime.now() - last_progress).total_seconds() >= 110:
                stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
                with PROGRESS.open('a', encoding='utf-8') as stream:
                    stream.write(f'\n- {stamp}《sins of KALEIDO》实机启动排查：已比对{number}/{len(members)}份RomFS资源的原版与补丁，检查平台、引擎设置、纹理契约及字体内存；尚未确认根因，未改动成品。\n')
                last_progress = datetime.now()
    report['summary'] = {'resource_files_compared': len(report['resource_files']), 'parse_error_count': len(report['parse_errors']), 'missing_source_count': len(report['missing_sources']), 'changed_engine_configuration_objects': len(report['changed_engine_configuration_objects']), 'platform_mismatches': [item['path'] for item in report['resource_files'] if item.get('serialized_platforms') != item.get('source_platforms')], 'object_set_mismatches': [item['path'] for item in report['resource_files'] if not item.get('object_sets_equal', True)], 'changed_textures': sum((item['changed'] for item in report['textures'])), 'texture_contract_changes': sum((bool(item['changed_contract_fields']) for item in report['textures'])), 'source_texture_declared_bytes': sum((item['source'].get('m_CompleteImageSize') or 0 for item in report['textures'])), 'patched_texture_declared_bytes': sum((item['patched'].get('m_CompleteImageSize') or 0 for item in report['textures'])), 'changed_embedded_font_bytes': sum((item['patched_embedded_font_bytes'] for item in report['fonts']))}
    (WORK / 'unity_resource_comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['summary'], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
