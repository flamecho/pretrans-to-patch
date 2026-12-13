"""Preserve compact evidence only after final ZIP application/build pass."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
WORK = Path(__file__).resolve().parent.parent
REPORT = Path(_ptp_config.value('input_d9ec672662'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))

def main():
    release = read_json(WORK / 'reports/gui_release_v130_zip_proof.json')
    gui = read_json(WORK / 'gui_tests_v130_c/reference_gui_verification.json')
    final = read_json(WORK / 'gui_final_v130_发布包回读/final_packaged_proof.json')
    assert gui['all_passed'] and gui['inputs_preserved'] and final['all_passed']
    assert final['packaged_source_powershell51_build_identical']
    assert sha(release['zip']) == release['sha256']
    assert sha(release['exe']) == release['exe_sha256'] == final['rebuilt_sha256']
    out = Path(release['release_directory']).parent
    retained = {'[PSP-JP]Jewelic Nightmare_v1.0.0_简体中文补丁_20261206.zip': '7900a401507157cf12cf4700bf3e7e94bfef3c0b2e1a5b2020cc2a0e242c4a4e', '[PSP-JP]Jewelic Nightmare_可视化ISO工具_v1.1.0_20261206_r2.zip': '6dfdcb36fbb01fd1ae6ae724d847646a786eb922df64ae123dc593bd815949ef', '[PSP-JP]Jewelic Nightmare_可视化ISO工具_v1.2.0_20261206_r2.zip': '093c7f4072d65ebcf0f525298157176c4921ba80ada77769c2c23341276c83b0'}
    for name, digest in retained.items():
        assert sha(out / name) == digest, ('Old release changed', name)
    evidence = REPORT / '可视化ISO工具_v1.3.0_核验'
    report = REPORT / '可视化ISO工具交付报告_v1.3.0.md'
    assert not evidence.exists() and (not report.exists())
    evidence.mkdir()
    copies = _ptp_config.value('copies_24319126a8')
    for name, relative in copies.items():
        shutil.copyfile(WORK / relative, evidence / name)
    code = evidence / '封装验证源码'
    code.mkdir()
    for name in ['package_gui_release_v130.py', 'verify_final_bundle_v130.py', 'record_gui_v130_delivery.py']:
        shutil.copyfile(WORK / 'sources' / name, code / name)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    preservation = dict(timestamp=stamp, old_release_hashes_unchanged=retained, original_iso_preserved=final['original_iso_preserved'], test_inputs_preserved=gui['inputs_preserved'] and final['test_input_preserved'], previous_delivery_folder='Previously absent at documented path; no restoration or search performed', cleanup_performed=False, recycled_files=[], game_runtime_tested=False, runtime_tested=False)
    (evidence / '原版及旧成品保留记录.json').write_text(json.dumps(preservation, ensure_ascii=False, indent=2), encoding='utf-8')
    files = sorted((path for path in evidence.rglob('*') if path.is_file()))
    (evidence / 'SHA256SUMS.txt').write_text(''.join((f'{sha(path)}  {path.relative_to(evidence).as_posix()}\n' for path in files)), encoding='utf-8')
    actual = final['actual_packaged_gui_application']['independent']
    text = f"# Jewelic Nightmare 简洁可视化 ISO 工具 v1.3.0 交付报告\n\n时间：{stamp}{_ptp_config.value('text_data_c5bf65da01')}{release['exe']}\n\n完整 ZIP（含中文运行说明、构建源码、字体许可、来源及校验清单）：{release['zip']}\n\nEXE：{release['exe_bytes']} 字节；SHA-256：{release['exe_sha256']}\n\nZIP：{release['bytes']} 字节；SHA-256：{release['sha256']}{_ptp_config.value('text_data_713f4377a7')}{release['members']}{_ptp_config.value('text_data_53a4735472')}{actual['physical']}字节，SHA-256 {actual['sha256']}；全部26文件与允许修改范围外的{actual['unchanged_raw_bytes']}{_ptp_config.value('text_data_61356585bd')}{evidence}。含当前十项GUI核验、最终ZIP核验、包内EXE实际合成/源码重建、目标窗口截图、日志滚动、内部文件清单、既有底层证据、封装验证源码及SHA256SUMS。\n"
    report.write_text(text, encoding='utf-8')
    progress = Path(_ptp_config.value('input_031426f0b8'))
    with progress.open('a', encoding='utf-8') as stream:
        stream.write(f"\n## {stamp}{_ptp_config.value('text_data_d4f9a7e851')}{release['exe']}\n完整包：{release['zip']}\nZIP SHA256：{release['sha256']}\n报告：{report}\n译文/字库/内嵌差分和游戏核心保持；原盘、旧成品保留，未清理、未运行游戏，等待用户验收。\n")
    print(json.dumps(dict(report=str(report), evidence=str(evidence), timestamp=stamp, all_passed=True), ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
