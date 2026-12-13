"""Release the font-covered name policy with native-backed evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_55908fe685 as _ptp_config
import argparse
import json
import shutil
import zipfile
from pathlib import Path
from finalize_bootfix_v011 import write_once_or_equal
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import read_json
VERSION = '0.1.4'
ROOT = WORK / 'analysis/nameentry_v014'
STAGE = WORK / 'build/nameentry_v014/stage'
FILENAME = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.4_20261207.zip'

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def package():
    baseline = read_json(WORK / 'analysis/nameentry_v013/release_final.json')
    assert sha(Path(baseline['path']).read_bytes()) == baseline['sha256']
    verification = read_json(ROOT / 'stage_verification.json')
    behavior = read_json(ROOT / 'stage_behavior_checks.json')
    scope = read_json(ROOT / 'exact_scope.json')
    build = read_json(ROOT / 'build_audit.json')
    native = read_json(ROOT / 'native_converter_controls.json')
    contract = read_json(ROOT / 'native/confirmed_whitelist_contract.json')
    assert verification['passed'] and verification['resources'] == 32
    assert behavior['passed'] and behavior['ascii_letter_digit_tests_both_fields'] == 124
    assert len(behavior['mixed_name_flow_cases']) == 28 and behavior['added_han_checked'] == 1175
    assert behavior['v013_ascii_failure_reproduced_with_native_converter']
    assert scope['baseline_sha256'] == baseline['sha256'] and scope['unchanged_resource_files'] == 31
    assert len(scope['changed_resources']) == 1 and build['version'] == VERSION
    destination = Path(read_json(WORK / 'intake/project.json')['output_root']) / FILENAME
    partial = destination.with_suffix('.zip.partial')
    assert not destination.exists() and (not partial.exists())
    replaced = {'安装说明.txt', '发布清单.json', '静态核验.json', 'SHA256SUMS.txt'}
    payload = {}
    with zipfile.ZipFile(baseline['path']) as old:
        assert old.testzip() is None
        manifest = json.loads(old.read('发布清单.json'))
        assert manifest['version'] == '0.1.3'
        previous_scope = manifest['nameentry_repair']
        for name in old.namelist():
            if name.startswith('atmosphere/') or name in replaced:
                continue
            target = name if name.startswith('字体许可证/') else '历史证据/v0.1.3发布包/' + name
            assert target not in payload
            payload[target] = old.read(name)
        notes = old.read('安装说明.txt').decode('utf-8-sig')
        title = manifest['name'].removesuffix(' 简体中文补丁')
        marker = title + '\nNintendo Switch 简体中文补丁 v0.1.3'
        assert notes.count(marker) == 1
        basic_notes = marker.replace('v0.1.3', 'v0.1.4') + notes.split(marker, 1)[1]
        changes = []
        for row in build['resources']:
            data = (STAGE / row['path']).read_bytes()
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
            prior = old.read(row['path'])
            if prior != data:
                changes.append(row['path'])
                assert sha(prior) == scope['changed_resources'][0]['before_sha256']
                assert sha(data) == scope['changed_resources'][0]['after_sha256']
            payload[row['path']] = data
        assert changes == [scope['changed_resources'][0]['path']]
    intro = _ptp_config.value('text_data_f9295cfc4f')
    manifest.setdefault('nameentry_history', {})['0.1.3'] = {'scope': previous_scope, 'user_result': 'failed_name_entry_including_halfwidth_English', 'superseded_by': VERSION, 'prior_service_model_did_not_reproduce_native_whitelist': True}
    manifest.setdefault('prior_user_runtime_results', {})['v0.1.3'] = 'name_entry_still_rejected_including_English'
    manifest.update(version=VERSION, resources=build['resources'], nameentry_repair=scope, nameentry_behavior_evidence={'path': '姓名输入行为核验.json', 'native_converter': behavior['native_converter'], 'remaining_test_doubles': behavior['remaining_test_doubles'], 'ascii_letter_digit_tests_both_fields': 124, 'mixed_name_flow_cases': 28, 'added_han_checked': 1175}, runtime_status='awaiting_user_nameentry_retest', runtime_tested=False)
    payload['安装说明.txt'] = (intro + basic_notes).encode('utf-8-sig')
    for name, obj in (('发布清单.json', manifest), ('静态核验.json', verification), ('姓名输入修订_v0.1.4.json', scope), ('姓名输入行为核验.json', behavior), ('原生姓名转换对照.json', native), ('原生姓名白名单核验.json', contract)):
        payload[name] = json_bytes(obj)
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    with zipfile.ZipFile(partial, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(partial) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist())) == len(payload)
        assert set(archive.namelist()) == payload.keys()
        for name, data in payload.items():
            assert archive.read(name) == data
    partial.rename(destination)
    record = {'version': VERSION, 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'zip_members': len(payload), 'runtime_resources': 32, 'baseline_path': baseline['path'], 'baseline_sha256': baseline['sha256'], 'readback_pending': True, 'static_verified': False, 'runtime_tested': False, 'accepted_by_user': False}
    save_json(ROOT / 'release_candidate.json', record)
    update_state(stage='v014_nameentry_packaged_pending_readback', release_candidate=record, pending=['Final ZIP resource and native-backed Lua readback', 'Eden replacement', 'User name-entry retest'])
    progress(f'v0.1.4正式候选ZIP已封包：{len(payload)}成员/32资源，其他31资源与v0.1.3一致；准备直接核验ZIP内资源和姓名输入行为，旧发布包保留。')
    print(json.dumps(record, ensure_ascii=False, indent=2))

def finalize():
    release = read_json(ROOT / 'release_candidate.json')
    verification = read_json(ROOT / 'release_readback.json')
    behavior = read_json(ROOT / 'release_behavior_checks.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    assert behavior['passed'] and behavior['from_zip'] == verification['zip'] == release['path']
    assert behavior['v013_ascii_failure_reproduced_with_native_converter']
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    assert sha(Path(release['baseline_path']).read_bytes()) == release['baseline_sha256']
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == VERSION and manifest['runtime_tested'] is False
        assert manifest['resources'] == read_json(ROOT / 'build_audit.json')['resources']
        assert len(archive.namelist()) == release['zip_members']
        notes = archive.read('安装说明.txt')
    checksum = path.with_suffix('.zip.sha256')
    instructions = path.with_name(path.stem + '_安装说明.txt')
    write_once_or_equal(checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))
    write_once_or_equal(instructions, notes)
    release.update(readback_pending=False, static_verified=True, instructions=str(instructions), checksum_file=str(checksum), runtime_status='awaiting_user_nameentry_retest')
    save_json(ROOT / 'release_final.json', release)
    save_json(WORK / 'analysis/release_final.json', release)
    save_json(REPORT / '正式发布_v0.1.4.json', release)
    save_json(REPORT / '正式发布.json', release)
    evidence = REPORT / '姓名输入修订_v0.1.4证据'
    evidence.mkdir(exist_ok=True)
    for name in ('build_audit.json', 'exact_scope.json', 'stage_verification.json', 'stage_behavior_checks.json', 'release_readback.json', 'release_behavior_checks.json', 'helper_source.lua', 'native_converter_controls.json', 'native/confirmed_whitelist_contract.json'):
        target = evidence / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
        assert (ROOT / name).read_bytes() == target.read_bytes()
    for name in ('native_name_converter.py', 'nameentry_font_policy_v014.py', 'build_nameentry_v014.py', 'check_nameentry_v014.py', 'verify_native_patch.py', 'release_nameentry_v014.py', 'install_nameentry_v014.py'):
        target = evidence / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(WORK / 'sources' / name, target)
        assert (WORK / 'sources' / name).read_bytes() == target.read_bytes()
    defect = read_json(ROOT / 'defect.json')
    defect.update(status='native_failure_reproduced_repair_packaged_pending_user_retest', repair_version=VERSION, release_sha256=release['sha256'], actual_native_converter_reproduced=True, native_root_cause='Japanese static whitelist excludes halfwidth Latin and digits; v013 retained this rejection', old_model_validation_superseded=True, runtime_tested=False)
    save_json(ROOT / 'defect.json', defect)
    save_json(REPORT / '姓名输入缺陷_v0.1.3.json', defect)
    report = f"# v0.1.4 姓名输入修订\n\n日期：2026-12-07。用户反馈v0.1.3仍提示含不可输入字符，包括英文；旧姓名修订未验收。\n\n- ZIP：`{path}`\n- 大小：{release['bytes']:,}字节；SHA-256：`{release['sha256']}`。\n- 本体010068300E08E000，更新1.2.1（262144），三个原可选DLC各v65536；完整32资源，{release['zip_members']}{_ptp_config.value('text_data_9341ab5509')}"
    (REPORT / '发布报告_v0.1.4_20261207.md').write_text(report, encoding='utf-8')
    update_state(stage='v014_nameentry_verified_pending_install_and_retest', release=release, release_candidate=release, nameentry_defect=defect, static_verified=True, runtime_tested=False, pending=['Eden replacement', 'User surname/given-name and dialogue display retest'])
    progress(f"v0.1.4正式ZIP资源回读和原生支撑Lua回归通过，SHA256 {release['sha256']}；已保存独立证据和安装说明，准备实际替换Eden。未启动游戏，等待用户姓名输入复测。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    finalize() if args.finalize else package()
