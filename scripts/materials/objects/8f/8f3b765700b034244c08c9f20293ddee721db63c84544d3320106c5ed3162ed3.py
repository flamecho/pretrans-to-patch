"""Package the narrow native-resource repair without overwriting v0.1.0."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import zipfile
from pathlib import Path
from project_io import REPORT, WORK, progress, save_json, sha, update_state
VERSION = '0.1.1'
FILENAME = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.1_20261207.zip'

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def main():
    baseline = read_json(WORK / 'analysis/black_screen_v010/release_v010.json')
    previous = Path(baseline['path'])
    assert sha(previous.read_bytes()) == baseline['sha256']
    verification = read_json(WORK / 'analysis/stage_verification.json')
    build = read_json(WORK / 'analysis/build_audit.json')
    scope = read_json(WORK / 'analysis/bootfix_v011/scope_and_negative_controls.json')
    assert verification['passed'] and verification['resources'] == 32
    assert scope['revised_candidate_checked'] and (not scope['revised_issues'])
    assert len(scope['changed_archives']) == 14
    assert len(scope['changed_text_count_fields']) == 104
    assert scope['font_scenario_lua_tables_textures_animations_equal_to_v010']
    output = Path(read_json(WORK / 'intake/project.json')['output_root'])
    destination = output / FILENAME
    pending = destination.with_suffix('.zip.partial')
    assert not destination.exists() and (not pending.exists()), 'Refusing to overwrite a release or incomplete attempt'
    with zipfile.ZipFile(previous) as old:
        assert old.testzip() is None
        manifest = json.loads(old.read('发布清单.json'))
        notes = old.read('安装说明.txt').decode('utf-8-sig').replace('v0.1.0', 'v0.1.1')
        payload = {name: old.read(name) for name in old.namelist() if name.startswith('字体许可证/')}
        old_resources = {row['path']: row for row in manifest['resources']}
        assert old_resources.keys() == {row['path'] for row in build['resources']}
        changed_paths = []
        for row in build['resources']:
            data = (WORK / 'build/stage' / row['path']).read_bytes()
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
            payload[row['path']] = data
            if row['sha256'] != old_resources[row['path']]['sha256']:
                changed_paths.append(row['path'])
        assert len(changed_paths) == 14
        assert {p.rsplit('/', 1)[1] for p in changed_paths} == set(scope['changed_archives'])
    repair = {'version': VERSION, 'baseline_version': '0.1.0', 'baseline_sha256': baseline['sha256'], 'baseline_status': 'user-reported black screen on Eden and Nintendo Switch hardware', 'confirmed_defects': {'embedded_bntx_alignment_violations_fixed': 13, 'bflyt_txt1_capacity_length_field_pairs_fixed': 104}, 'changed_resource_paths': changed_paths, 'retail_positive_control_issues': scope['retail_positive_control_issues'], 'negative_control_issue_counts': scope['v010_negative_control_issue_counts'], 'corrected_scene_archives_checked': 14, 'corrected_native_layout_issues': [], 'unchanged_raw_members_proven': scope['unchanged_raw_members_proven'], 'font_scenario_lua_tables_textures_animations_equal_to_v010': True, 'runtime_tested': False, 'runtime_status': 'structural defects corrected; user boot retest pending; sole cause not established'}
    manifest.update(version=VERSION, resources=build['resources'], runtime_tested=False, runtime_status='awaiting user boot retest after v0.1.0 black-screen report', boot_structure_repair=repair)
    extra = _ptp_config.value('text_data_d68e328b4c')
    payload['安装说明.txt'] = (extra + notes).encode('utf-8-sig')
    for name, obj in (('发布清单.json', manifest), ('静态核验.json', verification), ('启动结构修订.json', repair)):
        payload[name] = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    with zipfile.ZipFile(pending, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(pending) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(payload) == 39
        assert set(archive.namelist()) == payload.keys()
        for name, data in payload.items():
            assert archive.read(name) == data
    pending.rename(destination)
    assert sha(previous.read_bytes()) == baseline['sha256']
    record = {'version': VERSION, 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'runtime_tested': False, 'readback_pending': True, 'static_verified': False, 'accepted_by_user': False, 'baseline_preserved': baseline, 'zip_members': len(payload)}
    save_json(WORK / 'analysis/bootfix_v011/release_candidate.json', record)
    save_json(WORK / 'analysis/release_candidate.json', record)
    save_json(REPORT / '黑屏排查/v0.1.1封装修订.json', repair)
    update_state(stage='bootfix_v011_packaged_pending_independent_readback', patch_produced=True, static_verified=False, release_candidate=record, pending=['Independent v0.1.1 ZIP readback', 'Eden mod replacement', 'User boot retest'])
    progress('v0.1.1新ZIP已生成，39成员/32运行资源；v0.1.0原包哈希保持。正在从新ZIP独立解析脚本、字库与界面结构，尚不标记运行通过。')
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
