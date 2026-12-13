"""Versioned release and readback closure for the native streaming-order repair."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import shutil
import zipfile
from pathlib import Path
from finalize_bootfix_v011 import write_once_or_equal
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import read_json
ROOT = WORK / 'analysis/bootfix_v012'
FILENAME = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.2_20261207.zip'

def package_release():
    previous = read_json(WORK / 'analysis/bootfix_v011/release_final.json')
    assert sha(Path(previous['path']).read_bytes()) == previous['sha256']
    verification = read_json(ROOT / 'stage_verification.json')
    assert verification['passed'] and verification['native_bea_directory_stream_order_checked']
    build = read_json(ROOT / 'build_audit.json')
    scope = read_json(ROOT / 'exact_scope.json')
    controls = read_json(ROOT / 'native_stream_controls.json')
    assert controls['totals'] == {'retail_issues': 0, 'v011_issues': 41, 'corrected_issues': 0}
    for item in controls['affected_archives'].values():
        assert item['actual_native_decoder_failure']['retry_loop_did_not_exit']
    destination = Path(read_json(WORK / 'intake/project.json')['output_root']) / FILENAME
    partial = destination.with_suffix('.zip.partial')
    assert not destination.exists() and (not partial.exists())
    with zipfile.ZipFile(previous['path']) as old:
        manifest = json.loads(old.read('发布清单.json'))
        payload = {name: old.read(name) for name in old.namelist() if name.startswith('字体许可证/')}
        payload['启动结构修订_v0.1.1.json'] = old.read('启动结构修订.json')
    original_release = previous['baseline_preserved']
    with zipfile.ZipFile(original_release['path']) as old:
        notes = old.read('安装说明.txt').decode('utf-8-sig').replace('v0.1.0', 'v0.1.2')
    intro = _ptp_config.value('text_data_30f6af4128')
    for row in build['resources']:
        data = (WORK / 'build/bootfix_v012/stage' / row['path']).read_bytes()
        assert len(data) == row['bytes'] and sha(data) == row['sha256']
        payload[row['path']] = data
    manifest.update(version='0.1.2', resources=build['resources'], native_stream_repair=scope, runtime_tested=False, runtime_status='awaiting_user_boot_retest', prior_user_runtime_results={'v0.1.0': 'failed_black_screen', 'v0.1.1': 'failed_to_start', 'unpatched_game': 'starts_successfully'})
    payload['安装说明.txt'] = (intro + notes).encode('utf-8-sig')
    for name, obj in (('发布清单.json', manifest), ('静态核验.json', verification), ('启动流式修订_v0.1.2.json', scope), ('原生流式读取对照.json', controls)):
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
    record = {'version': '0.1.2', 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'zip_members': len(payload), 'baseline_version': '0.1.1', 'baseline_path': previous['path'], 'baseline_sha256': previous['sha256'], 'static_verified': False, 'readback_pending': True, 'runtime_tested': False, 'accepted_by_user': False}
    save_json(ROOT / 'release_candidate.json', record)
    update_state(stage='v012_stream_repair_packaged_pending_readback', release_candidate=record, pending=['Independent v0.1.2 ZIP readback', 'Eden replacement', 'User runtime retest'])
    progress(f'v0.1.2新ZIP已写入指定NS目录，{len(payload)}成员/32资源；尚待从正式ZIP独立重读，旧版成品未覆盖。')
    print(json.dumps(record, ensure_ascii=False, indent=2))

def finalize_release():
    release = read_json(ROOT / 'release_candidate.json')
    verification = read_json(ROOT / 'release_readback.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    assert verification['native_bea_directory_stream_order_checked'] and verification['zip'] == release['path']
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    assert sha(Path(release['baseline_path']).read_bytes()) == release['baseline_sha256']
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['resources'] == read_json(ROOT / 'build_audit.json')['resources']
        assert manifest['version'] == '0.1.2' and manifest['runtime_tested'] is False
        assert len(archive.namelist()) == release['zip_members']
        notes = archive.read('安装说明.txt')
        for row in manifest['resources']:
            assert sha(archive.read(row['path'])) == row['sha256']
    instructions = path.with_name(path.stem + '_安装说明.txt')
    checksum = path.with_suffix('.zip.sha256')
    write_once_or_equal(instructions, notes)
    write_once_or_equal(checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))
    previous = Path(release['baseline_path'])
    warning = previous.with_name(previous.stem + '_已报告无法启动_请改用v0.1.2.txt')
    write_once_or_equal(warning, f'用户确认原版能启动、v0.1.1补丁无法启动；本版保留为历史记录，请勿再安装。\n新的修订候选：{path.name}\nv0.1.2修复流式读取顺序，已独立静态核验，游戏复测仍待用户确认。\n'.encode('utf-8-sig'))
    release.update(static_verified=True, readback_pending=False, checksum_file=str(checksum), instructions=str(instructions), runtime_status='awaiting_user_boot_retest')
    save_json(ROOT / 'release_final.json', release)
    save_json(WORK / 'analysis/release_final.json', release)
    save_json(REPORT / '正式发布_v0.1.2.json', release)
    save_json(REPORT / '正式发布.json', release)
    evidence = REPORT / '黑屏排查/v0.1.2核验证据'
    evidence.mkdir(parents=True, exist_ok=True)
    for name in ('build_audit.json', 'exact_scope.json', 'native_stream_controls.json', 'stage_verification.json', 'release_readback.json'):
        shutil.copy2(ROOT / name, evidence / name)
        assert (ROOT / name).read_bytes() == (evidence / name).read_bytes()
    defect = read_json(REPORT / '启动黑屏缺陷_v0.1.1.json')
    defect.update(status='native_streaming_wrong_input_and_retry_hang_reproduced_repair_pending_user_retest', repair_version='0.1.2', repair_sha256=release['sha256'], native_directory_order_violations=41, runtime_tested=False)
    save_json(REPORT / '启动黑屏缺陷_v0.1.1.json', defect)
    text = f"# v0.1.2 原生流式读取修订报告\n\n日期：2026-12-07。用户确认原版能启动，打补丁则不能启动；v0.1.0/v0.1.1运行可用结论均不成立。\n\n- 新ZIP：`{path}`\n- 大小：{release['bytes']:,}字节；SHA-256：`{release['sha256']}`。\n- 适用：010068300E08E000，更新1.2.1/CNMT262144；DLC 010068300E08F001/F002/F003。\n- 完整32个运行资源，共{release['zip_members']}{_ptp_config.value('text_data_fa4f6d85c4')}"
    (REPORT / '发布报告_v0.1.2_20261207.md').write_text(text, encoding='utf-8')
    update_state(stage='v012_stream_repair_verified_pending_install_and_retest', release=release, release_candidate=release, known_runtime_defect=defect, static_verified=True, runtime_tested=False, pending=['Eden replacement', 'User runtime retest'])
    progress(f"v0.1.2正式ZIP完整独立回读通过，41处原生目录顺序错误已修正，所有成员内容冻结；SHA256 {release['sha256']}。准备替换Eden供用户复测，未声称游戏启动已通过。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    finalize_release() if args.finalize else package_release()
