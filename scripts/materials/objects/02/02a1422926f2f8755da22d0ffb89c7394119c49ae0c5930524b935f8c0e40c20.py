"""Package and finalize the single-member name-entry compatibility revision."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import argparse
import json
import shutil
import zipfile
from pathlib import Path
from finalize_bootfix_v011 import write_once_or_equal
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import read_json
ROOT = WORK / 'analysis/nameentry_v013'
FILENAME = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.3_20261207.zip'

def package():
    baseline = read_json(WORK / 'analysis/bootfix_v012/release_final.json')
    assert sha(Path(baseline['path']).read_bytes()) == baseline['sha256']
    verification = read_json(ROOT / 'stage_verification.json')
    behavior = read_json(ROOT / 'stage_behavior_checks.json')
    scope = read_json(ROOT / 'exact_scope.json')
    build = read_json(ROOT / 'build_audit.json')
    assert verification['passed'] and behavior['passed']
    assert behavior['added_han_glyphs_exhaustively_checked'] == 1175
    destination = Path(read_json(WORK / 'intake/project.json')['output_root']) / FILENAME
    partial = destination.with_suffix('.zip.partial')
    assert not destination.exists() and (not partial.exists())
    replace = {'安装说明.txt', '发布清单.json', '静态核验.json', 'SHA256SUMS.txt'}
    with zipfile.ZipFile(baseline['path']) as old:
        assert old.testzip() is None
        payload = {name: old.read(name) for name in old.namelist() if not name.startswith('atmosphere/') and name not in replace}
        manifest = json.loads(old.read('发布清单.json'))
        notes = old.read('安装说明.txt').decode('utf-8-sig')
    notes = notes.replace(_ptp_config.value('original_text_062b358c80'), _ptp_config.value('replacement_text_824e76264c'))
    intro = _ptp_config.value('text_data_73282be005')
    for row in build['resources']:
        data = (WORK / 'build/nameentry_v013/stage' / row['path']).read_bytes()
        assert len(data) == row['bytes'] and sha(data) == row['sha256']
        payload[row['path']] = data
    manifest.update(version='0.1.3', resources=build['resources'], nameentry_repair=scope, runtime_status='awaiting_user_nameentry_retest', runtime_tested=False)
    payload['安装说明.txt'] = (intro + notes).encode('utf-8-sig')
    for name, obj in (('发布清单.json', manifest), ('静态核验.json', verification), ('姓名输入修订_v0.1.3.json', scope), ('姓名输入行为核验.json', behavior)):
        payload[name] = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    with zipfile.ZipFile(partial, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(partial) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(payload)
        assert set(archive.namelist()) == payload.keys()
        for name, data in payload.items():
            assert archive.read(name) == data
    partial.rename(destination)
    record = {'version': '0.1.3', 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'zip_members': len(payload), 'baseline_path': baseline['path'], 'baseline_sha256': baseline['sha256'], 'readback_pending': True, 'static_verified': False, 'runtime_tested': False, 'accepted_by_user': False}
    save_json(ROOT / 'release_candidate.json', record)
    update_state(stage='v013_nameentry_packaged_pending_readback', release_candidate=record, pending=['Final ZIP readback and Lua behavior checks', 'Eden replacement', 'User name-entry retest'])
    progress(f'v0.1.3姓名输入修订ZIP已生成，{len(payload)}成员/32资源；正在对正式ZIP中的实际Lua再运行结构和行为核验。')
    print(json.dumps(record, ensure_ascii=False, indent=2))

def finalize():
    release = read_json(ROOT / 'release_candidate.json')
    verification = read_json(ROOT / 'release_readback.json')
    behavior = read_json(ROOT / 'release_behavior_checks.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    assert behavior['passed'] and behavior['from_zip'] == verification['zip'] == release['path']
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    assert sha(Path(release['baseline_path']).read_bytes()) == release['baseline_sha256']
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == '0.1.3'
        assert manifest['resources'] == read_json(ROOT / 'build_audit.json')['resources']
        assert len(archive.namelist()) == release['zip_members']
        notes = archive.read('安装说明.txt')
    checksum, instructions = (path.with_suffix('.zip.sha256'), path.with_name(path.stem + '_安装说明.txt'))
    write_once_or_equal(checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))
    write_once_or_equal(instructions, notes)
    release.update(readback_pending=False, static_verified=True, instructions=str(instructions), checksum_file=str(checksum), runtime_status='awaiting_user_nameentry_retest')
    save_json(ROOT / 'release_final.json', release)
    save_json(WORK / 'analysis/release_final.json', release)
    save_json(REPORT / '正式发布_v0.1.3.json', release)
    save_json(REPORT / '正式发布.json', release)
    evidence = REPORT / '姓名输入修订_v0.1.3证据'
    evidence.mkdir(exist_ok=True)
    for name in ('build_audit.json', 'exact_scope.json', 'stage_verification.json', 'stage_behavior_checks.json', 'release_readback.json', 'release_behavior_checks.json', 'nameentry_original_disassembly.txt', 'helper_source.lua'):
        shutil.copy2(ROOT / name, evidence / name)
        assert (ROOT / name).read_bytes() == (evidence / name).read_bytes()
    defect = read_json(ROOT / 'defect.json')
    defect.update(status='narrow_added_han_admission_implemented_pending_user_retest', repair_version='0.1.3', release_sha256=release['sha256'], actual_native_converter_reproduced=False, behavior_tests_use_explicit_game_service_models=True)
    save_json(REPORT / '姓名输入缺陷_v0.1.2.json', defect)
    report = f"# v0.1.3 姓名输入修订\n\n日期：2026-12-07。用户反馈取名时提示含不可输入字符，尚未提供具体所输姓名。\n\n- ZIP：`{path}`\n- 大小：{release['bytes']:,}字节；SHA-256：`{release['sha256']}`。\n- 适用本体010068300E08E000、更新1.2.1及原三个可选DLC；完整32资源，{release['zip_members']}{_ptp_config.value('text_data_5de27183d8')}"
    (REPORT / '发布报告_v0.1.3_20261207.md').write_text(report, encoding='utf-8')
    update_state(stage='v013_nameentry_verified_pending_install_and_retest', release=release, release_candidate=release, nameentry_defect=defect, static_verified=True, runtime_tested=False, pending=['Eden replacement', 'User name-entry and dialogue-display retest'])
    progress(f"v0.1.3正式包回读及实际Lua行为核验通过：仅一个Lua成员变化，姓名新增汉字兼容逻辑就绪；SHA256 {release['sha256']}。准备替换Eden，游戏运行仍待用户复测。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    finalize() if args.finalize else package()
