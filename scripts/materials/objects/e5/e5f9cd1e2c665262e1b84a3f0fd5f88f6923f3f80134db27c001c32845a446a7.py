"""Independently bind installed bytes, native font and name helper to the release."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import json
import os
import stat
import zipfile
from pathlib import Path, PurePosixPath
from nameentry_font_policy_v014 import verify_structure
from native_font import NativeFont
from patch_codecs import members, parse, unpack
from project_io import REPORT, WORK, progress, save_json, sha, update_state
ROOT = WORK / 'analysis'

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def file_snapshot(root):
    if not root.exists():
        return None
    result = {}
    for folder, directories, names in os.walk(root, followlinks=False):
        for name in directories + names:
            path = Path(folder) / name
            assert not path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        for name in names:
            path = Path(folder) / name
            result[path.relative_to(root).as_posix()] = {'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())}
    return result

def member(data, name):
    entries = {row[0]: row for row in members(data)}
    return unpack(data, entries[name])

def main():
    release = read(ROOT / 'release_final.json')
    installation = read(ROOT / 'eden_installation_latest.json')
    assert installation['state'] == 'installed_verified'
    assert installation['release_zip'] == release['path']
    package = Path(release['path'])
    assert sha(package.read_bytes()) == release['sha256'] == installation['release_sha256']
    load = Path(installation['load_root'])
    mod = installation['mod_name']
    actual_resources = {}
    groups = {}
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['application_id'] == '0100C2000E08C000'
        for row in manifest['resources']:
            parts = PurePosixPath(row['path']).parts
            tid = parts[2]
            relative = PurePosixPath(*parts[3:]).as_posix()
            target = load / tid / mod / relative
            data = target.read_bytes()
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
            assert data == archive.read(row['path'])
            groups.setdefault(tid, {})[relative] = {'bytes': len(data), 'sha256': sha(data)}
            actual_resources[row['path']] = data
        for tid, files in groups.items():
            assert file_snapshot(load / tid / mod) == files
    assert {tid: len(files) for tid, files in groups.items()} == {'0100C2000E08C000': 20, '0100C2000E08D001': 4, '0100C2000E08D002': 4, '0100C2000E08D003': 3}
    prefix = 'atmosphere/contents/0100C2000E08C000/romfs/Archive/'
    font_bytes = member(actual_resources[prefix + 'font.nxonnx32.jaJP.bea'], 'font/main.bffnt')
    assert sha(font_bytes) == release['font_sha256']
    font = NativeFont(font_bytes)
    approval = read(Path(_ptp_config.value('input_c8645937ef')))
    approved = NativeFont(Path(approval['approved_sample_font']).read_bytes())
    for character in approval['approved_sample_characters']:
        assert font.glyph(character).tobytes() == approved.glyph(character).tobytes()
        assert font.metrics[font.cmap[character]] == approved.metrics[approved.cmap[character]]
    required = set((ROOT / 'required_characters.txt').read_text(encoding='utf-8')) - {'\r', '\n'}
    assert len(required) == 3167
    missing = sorted(required - font.cmap.keys())
    assert not missing and len(font.cmap) == 8394
    name_bytes = member(actual_resources[prefix + 'lua.nxonnx32.bea'], 'lua/nameentry.lua')
    original = (WORK / 'original/effective/members/lua.nxonnx32.bea/lua/nameentry.lua').read_bytes()
    helper_checks = verify_structure(original, name_bytes)
    assert helper_checks == 8
    tag = parse(name_bytes[20:])['protos'][4]['protos'][0]['source']
    assert tag == '@chs_nameentry_font_policy_v014'
    behavior = read(ROOT / 'nameentry_behavior/release_behavior_checks.json')
    assert behavior['passed'] and behavior['from_zip'] == release['path']
    for path, digest in installation['config_sha256_before'].items():
        assert sha(Path(path).read_bytes()) == digest
    custom = load.parent / 'config/custom/0100C2000E08C000.ini'
    assert custom.exists() == installation['custom_config_existed_before']
    for tid, before in installation['sibling_snapshot_before'].items():
        assert file_snapshot(load / tid) == before
    assert Path(release['instructions']).read_bytes().decode('utf-8-sig').startswith(manifest['name'].removesuffix(' 简体中文补丁'))
    assert Path(release['checksum_file']).read_text(encoding='utf-8').split()[0] == release['sha256']
    result = {'passed': True, 'release_zip': release['path'], 'release_sha256': release['sha256'], 'installed_files_equal_to_final_zip': len(actual_resources), 'groups': {tid: len(files) for tid, files in groups.items()}, 'font_sha256': sha(font_bytes), 'font_mappings': len(font.cmap), 'required_characters': len(required), 'missing_glyphs': missing, 'approved_B_sample_pixels_and_metrics_equal': len(approval['approved_sample_characters']), 'nameentry_lua_sha256': sha(name_bytes), 'nameentry_structural_checks': helper_checks, 'nameentry_algorithm': tag, 'zip_nameentry_behavior_passed': True, 'configurations_unchanged': True, 'sibling_installation_unchanged': True, 'source_and_savedata_write_operations': 0, 'runtime_tested': False}
    save_json(ROOT / 'installed_readback.json', result)
    save_json(REPORT / '发布核验证据/installed_readback.json', result)
    text = '# Eden安装及最终回读\n\n'
    text += f"补丁：`{release['path']}`。\n\n"
    text += '已安装至以下目录，逐文件字节/哈希与最终ZIP完全一致：\n\n'
    for row in installation['installed']:
        text += f"- `{row['mod_path']}`：{row['files']}个文件。\n"
    text += _ptp_config.value('text_data_c0c8e40194')
    (REPORT / 'Eden安装与最终回读.md').write_text(text, encoding='utf-8')
    report = REPORT / '发布报告.md'
    existing = report.read_text(encoding='utf-8')
    marker = '## Eden安装结果'
    if marker not in existing:
        with report.open('a', encoding='utf-8') as handle:
            handle.write('\n' + marker + _ptp_config.value('text_data_cc7f3cb4e1'))
    update_state(stage='release_installed_awaiting_user_acceptance', patch_produced=True, static_verified=True, eden_installed=True, installed_readback=result, runtime_tested=False, pending=['User runtime, dialogue voice, name-entry and B-font acceptance'])
    progress(_ptp_config.value('text_data_c7e782c54a'))
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
