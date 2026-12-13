"""Versioned, whitelist-only release with actual final-ZIP application/build."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_2068f15b14'))
OUT = Path(_ptp_config.value('input_33b8db4f47'))
NAME = 'Jewelic_Nightmare_PSP_简体中文补丁_软换行修订_20261207'
EXE = 'Jewelic_Nightmare_SC_Patcher.exe'
REPORT = Path(_ptp_config.value('input_6863f20424'))
SOURCE_FILES = ['gui_main.c', 'patch_core.c', 'patch_core.h', 'iso_core.inc', 'file_manifest.h', 'file_manifest.json', 'app.manifest', 'app.rc.in', 'build.ps1', '构建说明.txt', 'gui_harness.py', 'verify_wrap_gui.py', 'iso_reader.py', 'iso_verify.py', 'make_manifest.py', 'make_test_iso.py']
sys.path.insert(0, str(ROOT / 'sources'))
from intake_and_audit import sha, progress

def read(path):
    return json.loads(Path(path).read_text('utf-8'))

def write(path, text):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(text)

def run(command, destination, timeout=600):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    try:
        output = result.stdout.decode('utf-8')
    except UnicodeDecodeError:
        output = result.stdout.decode('mbcs', errors='replace')
    write(destination, output)
    assert result.returncode == 0, output

def verify_bundle(archive_path, directory):
    with zipfile.ZipFile(archive_path) as archive:
        members = archive.namelist()
        expected = {NAME + '/' + path.relative_to(directory).as_posix(): path for path in directory.rglob('*') if path.is_file()}
        assert set(members) == set(expected) and len(members) == len(set(members)) == 26
        assert archive.testzip() is None
        for name, path in expected.items():
            assert archive.getinfo(name).file_size == path.stat().st_size
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha(path)
    checksums = dict(((line[66:], line[:64]) for line in (directory / 'SHA256SUMS.txt').read_text('utf-8').splitlines()))
    files = {path.relative_to(directory).as_posix(): path for path in directory.rglob('*') if path.is_file() and path.name != 'SHA256SUMS.txt'}
    assert set(checksums) == set(files)
    for name, path in files.items():
        assert sha(path) == checksums[name]
    manifest = read(directory / '发布清单.json')['files']
    assert set(manifest) == set(files) - {'发布清单.json'}
    for name, row in manifest.items():
        assert row['sha256'] == sha(files[name]) and row['bytes'] == files[name].stat().st_size

def main():
    gui = read(ROOT / 'gui_tests/gui_verification.json')
    resources = read(ROOT / 'reports/final_resource_readback.json')
    build = read(ROOT / 'reports/build_identity.json')
    reflow = read(ROOT / 'reports/review_signoff.json')
    assert gui['all_passed'] and resources['all_passed']
    assert sha(ROOT / 'gui_build' / EXE) == sha(ROOT / 'gui_rebuild_中文复核' / EXE) == build['gui_exe_sha256']
    source = ROOT / 'gui_source'
    old_readme = (OLD / 'gui_tool_v130/使用说明.txt').read_text('utf-8')
    old_readme = old_readme.replace(_ptp_config.value('original_text_947b677aa4'), _ptp_config.value('replacement_text_57ac916974')).replace(_ptp_config.value('original_text_a59e6524c6'), _ptp_config.value('replacement_text_b65374f372'))
    old_readme = old_readme.replace(_ptp_config.value('original_text_09b62bd892'), _ptp_config.value('replacement_text_a62b874b2f'))
    assert 'v1.3.0 仅调整' not in old_readme
    write(source / '使用说明.txt', old_readme + '\n请使用原版ISO重新生成本版。已汉化ISO不能作为原版输入。\n若旧输出名已经存在，请点击“更改…”选择新文件名；工具不会覆盖旧成品。\n')
    write(source / '构建说明.txt', _ptp_config.value('input_aee8bee657'))
    delivery, archive_path = (OUT / NAME, OUT / (NAME + '.zip'))
    assert not delivery.exists() and (not archive_path.exists()) and (not REPORT.exists())
    delivery.mkdir()
    (delivery / '构建源码').mkdir()
    shutil.copyfile(ROOT / 'gui_build' / EXE, delivery / EXE)
    shutil.copyfile(source / '使用说明.txt', delivery / '使用说明.txt')
    for name in SOURCE_FILES:
        shutil.copyfile(source / name, delivery / '构建源码' / name)
    shutil.copyfile(OLD / 'release/Jewelic_Nightmare_v1.0.0/字体许可证_OFL.txt', delivery / '字体许可证_OFL.txt')
    history = (OLD / 'release/Jewelic_Nightmare_v1.0.0/来源与验证说明.txt').read_text('utf-8-sig')
    write(delivery / '汉化内容来源_历史记录.txt', _ptp_config.value('text_data_30d1efa4ea') + history)
    shutil.copyfile(ROOT / 'reports/软换行_前后对比.png', delivery / '软换行_前后对比.png')
    shutil.copyfile(ROOT / 'gui_tests/canonical_完成.png', delivery / '界面预览.png')
    write(delivery / '软换行修订说明.txt', _ptp_config.value('text_data_3fa40be966'))
    summary = dict(tool_version='1.4.0', patch_version='1.0.1', disc_id='ULJM06326', platform='PSP', game_runtime_tested=False, runtime_tested=False, gui_application_tested=True, reflow={key: value for key, value in reflow.items() if key != 'reviewed_plan_sha256'}, resource_audit={key: value for key, value in resources.items() if key != 'scripts'}, gui_cases_passed=list(gui['cases']), positive_outputs={key: row['independent'] for key, row in gui['cases'].items() if 'independent' in row}, standalone_rebuild_identical=True, exe_sha256=sha(delivery / EXE), payload_sha256=build['payload_sha256'], payload_bytes=build['payload_bytes'], compatibility='All 26 internal paths/sizes/SHA256; actual current ISO file positions', previous_content_scope='Image text remains Japanese; donor described as unproofread machine translation', gui_screenshot_note=gui.get('resumed_after_screenshot_failure'))
    write(delivery / '验证摘要.json', json.dumps(summary, ensure_ascii=False, indent=2))
    files = sorted((path for path in delivery.rglob('*') if path.is_file()))
    assert len(files) == 24
    hashes = {path.relative_to(delivery).as_posix(): sha(path) for path in files}
    manifest = dict(format='jewelic-gui-bundle-2', tool_version='1.4.0', patch_version='1.0.1', files={name: dict(bytes=(delivery / name).stat().st_size, sha256=value) for name, value in hashes.items()})
    write(delivery / '发布清单.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    hashes['发布清单.json'] = sha(delivery / '发布清单.json')
    write(delivery / 'SHA256SUMS.txt', ''.join((f'{value}  {name}\n' for name, value in sorted(hashes.items()))))
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(delivery.rglob('*')):
            if path.is_file():
                assert path.suffix.lower() not in ('.iso', '.partial', '.jnfiles', '.dns', '.bin', '.cpk')
                archive.write(path, NAME + '/' + path.relative_to(delivery).as_posix())
    verify_bundle(archive_path, delivery)
    release = dict(zip=str(archive_path), bytes=archive_path.stat().st_size, sha256=sha(archive_path), exe=str(delivery / EXE), exe_bytes=(delivery / EXE).stat().st_size, exe_sha256=sha(delivery / EXE), members=26, all_crc_whitelist_hashes_passed=True, runtime_tested=False)
    write(ROOT / 'reports/release_identity.json', json.dumps(release, ensure_ascii=False, indent=2))
    progress(f'新正式包已封装并通过26成员CRC/白名单/哈希清单校验：{archive_path}。开始用最终包内EXE再次处理重排ISO，并在中文路径独立重建包内源码；最终复验未结束，未覆盖旧版。')
    scratch = ROOT / 'final_package_readback'
    scratch.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(scratch)
    packaged = scratch / NAME
    verify_bundle(archive_path, packaged)
    reordered = OLD / 'gui_tests_v120_b/目录和文件全部重排_Joliet.iso'
    run([sys.executable, '-X', 'utf8', str(packaged / '构建源码/verify_wrap_gui.py'), '--exe', str(packaged / EXE), '--manifest', str(packaged / '构建源码/file_manifest.json'), '--source', str(reordered), '--canonical-sha256', gui['cases']['reordered']['independent']['sha256'], '--work', str(ROOT / 'final_package_application'), '--single'], ROOT / 'reports/final_package_application_log.txt')
    final_gui = read(ROOT / 'final_package_application/gui_verification.json')
    assert final_gui['all_passed']
    run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(packaged / '构建源码/build.ps1'), '-Toolchain', _ptp_config.value('input_1d2c503568'), '-OutputDirectory', str(scratch / '中文独立构建')], ROOT / 'reports/packaged_source_build_log.txt')
    assert sha(scratch / '中文独立构建' / EXE) == sha(packaged / EXE) == release['exe_sha256']
    assert sha(archive_path) == release['sha256']
    old_zip = OUT / 'Jewelic_Nightmare_PSP_简体中文补丁_20261206.zip'
    assert sha(old_zip) == '749517f9eb163d5a6eb4be3c606957a379986133b2474e8fc59eaa7106d923fc'
    final = dict(all_passed=True, final_zip_sha256=release['sha256'], actual_packaged_exe_application=True, independent=final_gui['cases']['canonical']['independent'], packaged_source_rebuild_identical=True, exe_sha256=release['exe_sha256'], previous_release_preserved=True, cleanup_performed=False, game_runtime_tested=False, runtime_tested=False)
    write(ROOT / 'reports/final_package_proof.json', json.dumps(final, ensure_ascii=False, indent=2))
    REPORT.mkdir()
    for name in ['baseline_proof.json', 'planning_summary.json', 'review_signoff.json', 'script_revision_proof.json', 'cpk_rebuild_proof.json', 'crypto_readback_proof.json', 'final_resource_readback.json', 'build_identity.json', 'release_identity.json', 'final_package_proof.json', 'final_package_application_log.txt', 'packaged_source_build_log.txt', '软换行_前后对比.png']:
        shutil.copyfile(ROOT / 'reports' / name, REPORT / name)
    shutil.copyfile(ROOT / 'gui_tests/gui_verification.json', REPORT / '实际GUI与三类ISO核验.json')
    shutil.copyfile(ROOT / 'final_package_application/gui_verification.json', REPORT / '最终包内程序核验.json')
    changed = [row for row in map(json.loads, (ROOT / 'reports/reviewed_wrap_plan.jsonl').read_text('utf-8').splitlines()) if row['changed']]
    write(REPORT / '软行变更记录.jsonl', ''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in changed)))
    (REPORT / '本作修订源码').mkdir()
    for path in (ROOT / 'sources').glob('*.py'):
        shutil.copyfile(path, REPORT / '本作修订源码' / path.name)
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    report_text = f"# Jewelic Nightmare 软换行修订 v1.0.1\n\n时间：{stamp}。汉化内容v1.0.1，工具内部v1.4.0。根据用户截图及五条换行规则完成本次修订；等待用户游戏内复测。\n\nEXE：{release['exe']}\n\nZIP：{release['zip']}\n\nZIP：{release['bytes']}字节；SHA256：{release['sha256']}\n\nEXE：{release['exe_bytes']}字节；SHA256：{release['exe_sha256']}{_ptp_config.value('text_data_1f20c2872a')}{resources['font_sha256']}{_ptp_config.value('text_data_bd9b1a9bb1')}{final['independent']['sha256']}{_ptp_config.value('text_data_2a01e08410')}"
    write(REPORT / '交付报告.md', report_text)
    evidence_files = sorted((path for path in REPORT.rglob('*') if path.is_file()))
    write(REPORT / 'SHA256SUMS.txt', ''.join((f'{sha(path)}  {path.relative_to(REPORT).as_posix()}\n' for path in evidence_files)))
    progress(f"软换行v1.0.1交付完成：{release['zip']}{_ptp_config.value('text_data_7cae338c8d')}{release['sha256']}。报告：{REPORT / '交付报告.md'}。未运行游戏、未清理、旧版保留，等待用户复测。")
    print(json.dumps(dict(**release, report=str(REPORT / '交付报告.md'), all_passed=True), ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
