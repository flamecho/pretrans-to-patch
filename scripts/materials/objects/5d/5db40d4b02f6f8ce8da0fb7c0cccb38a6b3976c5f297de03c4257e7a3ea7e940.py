"""Freeze compact audit evidence after all actual final-package checks pass."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
WORK = Path(__file__).resolve().parent.parent
REPORT = Path(_ptp_config.value('input_20c72ca7ad'))

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    release = json.loads((WORK / 'reports/gui_release_v120_zip_proof.json').read_text('utf-8'))
    gui = json.loads((WORK / 'gui_tests_v120_b/gui_verification.json').read_text('utf-8'))
    extra = json.loads((WORK / 'gui_extra_v120_b/extra_verification.json').read_text('utf-8'))
    final = json.loads((WORK / 'gui_final_v120_发布包回读_r2/final_packaged_proof.json').read_text('utf-8'))
    assert gui['all_passed'] and extra['all_passed'] and final['all_passed']
    assert sha(release['zip']) == release['sha256'] and sha(release['exe']) == release['exe_sha256']
    out = Path(release['release_directory']).parent
    retained = {'[PSP-JP]Jewelic Nightmare_v1.0.0_简体中文补丁_20261206.zip': '7900a401507157cf12cf4700bf3e7e94bfef3c0b2e1a5b2020cc2a0e242c4a4e', '[PSP-JP]Jewelic Nightmare_可视化ISO工具_v1.1.0_20261206_r2.zip': '6dfdcb36fbb01fd1ae6ae724d847646a786eb922df64ae123dc593bd815949ef', 'Jewelic_Nightmare_可视化ISO工具_v1.1.0_r2/Jewelic_Nightmare_ISO_GUI_v1.1.0.exe': '870884e38998e8127c7bfa1d78f67e5c5fe372cf631aa0b43119a8b8d6600a59'}
    for name, digest in retained.items():
        assert sha(out / name) == digest, ('old release changed', name)
    evidence = REPORT / '可视化ISO工具_v1.2.0_核验'
    evidence.mkdir(exist_ok=False)
    copies = _ptp_config.value('copies_8657190dbf')
    for name, path in copies.items():
        if name == '发布包源码构建日志.txt':
            raw = (WORK / path).read_bytes()
            try:
                log = raw.decode('utf-8')
            except UnicodeDecodeError:
                log = raw.decode('mbcs')
            (evidence / name).write_text(log, encoding='utf-8')
        else:
            shutil.copyfile(WORK / path, evidence / name)
    code = evidence / '封装验证源码'
    code.mkdir()
    for name in ['package_gui_release_v120.py', 'verify_final_bundle_v120.py', 'record_gui_v120_delivery.py']:
        shutil.copyfile(WORK / 'sources' / name, code / name)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    preservation = dict(timestamp=stamp, old_release_hashes_unchanged=retained, original_iso_preserved=final['original_iso_preserved'], test_input_preserved=final['test_input_preserved'], cleanup_performed=False, recycled_files=[], game_runtime_tested=False, runtime_tested=False)
    (evidence / '原版及旧成品保留记录.json').write_text(json.dumps(preservation, ensure_ascii=False, indent=2), encoding='utf-8')
    files = sorted((p for p in evidence.rglob('*') if p.is_file()))
    (evidence / 'SHA256SUMS.txt').write_text(''.join((f'{sha(p)}  {p.relative_to(evidence).as_posix()}\n' for p in files)), encoding='utf-8')
    proof = final['actual_packaged_gui_application']['independent']
    text = f"# Jewelic Nightmare 可视化 ISO 工具 v1.2.0 交付报告\n\n时间：{stamp}{_ptp_config.value('text_data_71589d70cc')}{release['exe']}\n\n完整 ZIP（含运行说明、字体许可、来源、构建及验证文件）：{release['zip']}\n\nEXE：{release['exe_bytes']} 字节，SHA-256：{release['exe_sha256']}\n\nZIP：{release['bytes']} 字节，SHA-256：{release['sha256']}{_ptp_config.value('text_data_18c39f98bb')}{len(gui['cases'])}条、补充检查{len(extra['cases'])}{_ptp_config.value('text_data_903bbd2e89')}{release['members']}{_ptp_config.value('text_data_ddaaf7812d')}{proof['physical']}字节，SHA-256 {proof['sha256']}；26文件、目录双视图及允许修改范围外的{proof['unchanged_raw_bytes']}{_ptp_config.value('text_data_71a5fcdda4')}{evidence}。包含主/补充GUI记录、独立原始字节核对、最终ZIP验证、包内实际程序及源码验证、截图、文件清单、封装验证源码和SHA256SUMS。\n"
    report = REPORT / '可视化ISO工具交付报告_v1.2.0.md'
    assert not report.exists()
    report.write_text(text, encoding='utf-8')
    progress = Path(_ptp_config.value('input_d4c00869b0'))
    with progress.open('a', encoding='utf-8') as f:
        f.write(f"\n## {stamp}{_ptp_config.value('text_data_6c192ceb36')}{release['exe']}\n完整包：{release['zip']}\nZIP SHA256：{release['sha256']}\n报告：{report}\n原盘和旧成品保留，未清理，未运行游戏，等待用户验收。\n")
    print(json.dumps(dict(report=str(report), evidence=str(evidence), timestamp=stamp, all_passed=True), ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
