"""Bind independent ZIP readback to the v0.1.1 release and durable evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import json
import shutil
import zipfile
from pathlib import Path
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import VERSION, read_json

def write_once_or_equal(path, data):
    if path.exists():
        assert path.read_bytes() == data, f'Different existing sidecar: {path}'
    else:
        with path.open('xb') as handle:
            handle.write(data)

def main():
    release = read_json(WORK / 'analysis/bootfix_v011/release_candidate.json')
    verification = read_json(WORK / 'analysis/release_readback.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    assert verification['zip'] == release['path'] and verification['runtime_tested'] is False
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == VERSION and manifest['runtime_tested'] is False
        assert manifest['resources'] == read_json(WORK / 'analysis/build_audit.json')['resources']
        assert len(archive.namelist()) == release['zip_members'] == 39
        notes = archive.read('安装说明.txt')
        for row in manifest['resources']:
            data = archive.read(row['path'])
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
    instructions = path.with_name(path.stem + '_安装说明.txt')
    checksum = path.with_suffix('.zip.sha256')
    write_once_or_equal(instructions, notes)
    write_once_or_equal(checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))
    previous = Path(release['baseline_preserved']['path'])
    assert sha(previous.read_bytes()) == release['baseline_preserved']['sha256']
    warning = previous.with_name(previous.stem + '_已报告黑屏_请改用v0.1.1.txt')
    write_once_or_equal(warning, f'v0.1.0已由用户报告在Eden和实机黑屏，保留为历史记录，请勿继续安装。\n新的结构修订候选：{path.name}\nv0.1.1已独立静态核验，运行复测仍待用户确认。\n'.encode('utf-8-sig'))
    evidence = REPORT / '黑屏排查/v0.1.1核验证据'
    evidence.mkdir(parents=True, exist_ok=True)
    copies = {'analysis/release_readback.json': '正式ZIP回读.json', 'analysis/stage_verification.json': '暂存资源核验.json', 'analysis/build_audit.json': '资源发布清单.json', 'analysis/bootfix_v011/scope_and_negative_controls.json': '修订范围与正负对照.json'}
    for source, target in copies.items():
        shutil.copy2(WORK / source, evidence / target)
        assert (WORK / source).read_bytes() == (evidence / target).read_bytes()
    release.update(readback_pending=False, static_verified=True, checksum_file=str(checksum), instructions=str(instructions), runtime_status='awaiting_user_boot_retest')
    save_json(WORK / 'analysis/bootfix_v011/release_final.json', release)
    save_json(WORK / 'analysis/release_final.json', release)
    save_json(REPORT / '正式发布_v0.1.1.json', release)
    save_json(REPORT / '正式发布.json', release)
    defect = read_json(REPORT / '启动黑屏缺陷_v0.1.0.json')
    defect.update(status='confirmed_structural_defects_corrected_pending_user_boot_retest', repair_version=VERSION, repair_release_sha256=release['sha256'], identified_defects={'bntx_alignment': 13, 'txt1_length_field_pairs': 104}, sole_cause_established=False, runtime_tested=False)
    save_json(REPORT / '启动黑屏缺陷_v0.1.0.json', defect)
    note = f"# v0.1.1 启动黑屏结构修订报告\n\n日期：2026-12-07。用户报告v0.1.0在Eden及实机黑屏；旧版保留为已知失败历史。\n\n- 新ZIP：`{path}`\n- 大小：{release['bytes']:,}字节。\n- SHA-256：`{release['sha256']}{_ptp_config.value('text_data_1cec6f7dc0')}{WORK / 'sources'}`。\n"
    (REPORT / '发布报告_v0.1.1_20261207.md').write_text(note, encoding='utf-8')
    update_state(stage='bootfix_v011_static_verified_pending_install_and_retest', patch_produced=True, static_verified=True, release=release, known_runtime_defect=defect, runtime_tested=False, pending=['Eden mod replacement', 'User boot retest on Eden/hardware'])
    progress(f"v0.1.1正式ZIP独立回读通过：39成员、32资源，原生对齐/文本容量检查0错误；SHA256 {release['sha256']}。正在准备Eden安全替换，运行复测待用户确认。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
