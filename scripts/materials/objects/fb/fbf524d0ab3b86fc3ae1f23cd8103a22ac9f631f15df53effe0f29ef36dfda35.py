"""Publish the UI revision with the identical verified game payload."""
import _ptp_source_config_6ea5c80753 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import zipfile
from PyInstaller.archive.readers import CArchiveReader
from intake import WORK, BASE, REPORT, DEST, record
EXE_NAME = 'STARDUST_LOVERS_简体中文补丁.exe'
ZIP_NAME = 'スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_v0.1.3.zip'
STAGE = WORK / 'build/release_v0.1.3'
OLD_ZIP_SHA = '8aa398b667fb1645d656a2031925f3ef70e8a2b06948ec1e588e50bd19eec002'
PAYLOAD_SHA = 'ccc84ef3fa0c05c2ce5cb283607b12b2e997f5c5a62612b9f6d2e8cd1ea11b66'
SKILL_SCRIPTS = Path(_ptp_config.value('input_45991b74a2'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def tool(name):
    spec = importlib.util.spec_from_file_location(name, SKILL_SCRIPTS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    archive_path = DEST / ZIP_NAME
    old_zip = DEST / ZIP_NAME.replace('v0.1.3', 'v0.1.2')
    assert not STAGE.exists() and (not archive_path.exists())
    assert sha(old_zip.read_bytes()) == OLD_ZIP_SHA
    frozen = json.loads((REPORT / '界面修订与冻结核验.json').read_text('utf-8'))
    interactions = json.loads((REPORT / '界面交互与布局核验.json').read_text('utf-8'))
    application = json.loads((REPORT / '精简界面EXE隔离应用核验.json').read_text('utf-8'))
    embedded = json.loads((REPORT / '补丁工具嵌入核验.json').read_text('utf-8'))
    window = json.loads((REPORT / '补丁工具窗口核验.json').read_text('utf-8'))
    assert frozen['status'] == interactions['status'] == application['status'] == 'PASS'
    assert window['gui']['actual_tk_window'] and window['gui']['normal_close_exit_code'] == 0
    exe = WORK / 'build/patcher_dist' / EXE_NAME
    assert sha(exe.read_bytes()) == embedded['sha256'] == application['exe_sha256']
    assert sha(CArchiveReader(str(exe)).extract('payload.zip')) == PAYLOAD_SHA
    assert (WORK / 'iso_files.py').read_bytes() == (BASE / 'iso_files.py').read_bytes()
    old_stage = BASE / 'build/release_v0.1.2'
    STAGE.mkdir()
    for path in old_stage.iterdir():
        if path.name not in (EXE_NAME, '使用说明.txt', '发布信息.json', '兼容性验证.json', 'SHA256SUMS.txt'):
            assert path.is_file()
            shutil.copyfile(path, STAGE / path.name)
    shutil.copyfile(exe, STAGE / EXE_NAME)
    release = json.loads((old_stage / '发布信息.json').read_text('utf-8'))
    release['version'] = '0.1.3'
    release['released_at'] = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    release['tool_revision'] = 'UI simplified to the user-selected Solomon Ring Wind reference; patch core and payload unchanged'
    release['compatibility_baseline_checks'] = {'version': '0.1.2', 'zip_sha256': OLD_ZIP_SHA, 'checks': release.pop('static_checks')}
    release['static_checks'] = {'unchanged_patch_core_ast_verified': True, 'unchanged_iso_reader_verified': True, 'identical_embedded_payload_sha256': PAYLOAD_SHA, 'final_exe_actual_gui_startup_and_normal_close_verified': True, 'gui_layout_and_callbacks_verified': True, 'gui_reference': 'Solomon Ring Wind 20261206', 'default_output': 'input stem + _简体中文.iso; beside input', 'window_displays_version': False, 'final_exe_multiextent_iso_actually_generated': True, 'independent_target_files_checked': 15, 'independent_physical_write_fragments': 5, 'input_and_outside_write_ranges_preserved': True, 'game_content_unchanged_from_v011_and_v012': True, 'no_game_emulator_or_hardware_started': True}
    release['patcher'] = {'filename': EXE_NAME, 'size': embedded['size'], 'sha256': embedded['sha256'], 'self_check_passed': True, 'embedded_payload_identity_verified': True, 'actual_gui_startup_and_normal_close_verified': True, 'iso_generation_method': 'final EXE --apply on previously verified relocated multiextent input'}
    release['evidence_reports'] = ['界面修订与冻结核验.json', '界面交互与布局核验.json', '补丁工具嵌入核验.json', '补丁工具窗口核验.json', '精简界面EXE隔离应用核验.json', '最终补丁ZIP回读_v0.1.3.json']
    write_json(STAGE / '发布信息.json', release)
    compatibility = json.loads((old_stage / '兼容性验证.json').read_text('utf-8'))
    compatibility['version'] = '0.1.3'
    compatibility['four_layout_and_eight_negative_test_baseline_version'] = '0.1.2'
    compatibility['current_core_and_iso_reader_identical_to_baseline'] = True
    compatibility['current_exe_independent_application_test'] = {'input_layout': 'relocated multiextent', 'internal_files': 15, 'physical_fragments': 5, 'all_target_files_identical_to_v011_and_v012': True, 'outside_ranges_and_input_preserved': True}
    write_json(STAGE / '兼容性验证.json', compatibility)
    readme = _ptp_config.value('text_data_cbf839cb96')
    (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{sha(p.read_bytes())}  {p.name}\n' for p in sorted(STAGE.iterdir()))), 'utf-8')
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.iterdir()):
            archive.write(path, path.name)
    verification = tool('verify_release_bundle_zip').verify_bundle(archive_path, STAGE)
    readback = WORK / 'build/final_zip_readback'
    readback.mkdir()
    with zipfile.ZipFile(archive_path) as archive:
        packaged = readback / EXE_NAME
        packaged.write_bytes(archive.read(EXE_NAME))
        hashes = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in hashes and sha(archive.read(name)) == digest
            hashes[name] = digest
        assert set(hashes) == set(archive.namelist()) - {'SHA256SUMS.txt'}
        assert not any((n.lower().endswith(('.iso', '.elf', '.nsp', '.xci', '.sqlite')) for n in archive.namelist()))
    checker = json.loads((WORK / 'pyinstaller_check_manifest.json').read_text('utf-8'))
    final_exe = tool('verify_pyinstaller_payloads').verify(packaged, checker)
    assert final_exe['sha256'] == application['exe_sha256']
    assert sha(CArchiveReader(str(packaged)).extract('payload.zip')) == PAYLOAD_SHA
    verification.update({'archive_size': archive_path.stat().st_size, 'archive_sha256': sha(archive_path.read_bytes()), 'checksum_manifest_complete': True, 'packaged_exe': final_exe, 'identical_game_payload_to_v012': True, 'runtime_tested': False})
    write_json(REPORT / '最终补丁ZIP回读_v0.1.3.json', verification)
    receipt = {'archive': str(archive_path), 'size': verification['archive_size'], 'sha256': verification['archive_sha256'], 'scope': 'reference-based UI simplification', 'game_payload_unchanged': True, 'runtime_tested': False, 'cleanup_performed': False, 'previous_releases_preserved': True}
    write_json(REPORT / '交付清单_v0.1.3.json', receipt)
    final_report = f"# STARDUST LOVERS PSP v0.1.3 界面修订\n\n补丁：`{archive_path}`\n\n大小：{receipt['size']:,}字节。\n\nSHA256：`{receipt['sha256']}{_ptp_config.value('text_data_fcad143e71')}{PAYLOAD_SHA}{_ptp_config.value('text_data_5318c7dd52')}"
    (REPORT / '最终交付报告_v0.1.3.md').write_text(final_report, 'utf-8')
    status_path = REPORT.parent / '阶段状态.md'
    backup = REPORT / '阶段状态_v0.1.3发布前历史.md'
    assert not backup.exists()
    shutil.copyfile(status_path, backup)
    status = f"# PSP《スカーレッドライダーゼクス STARDUST LOVERS》汉化阶段状态\n\n当前状态：`PATCHER_V013_REFERENCE_UI_RELEASED_RUNTIME_UNTESTED`。\n\n最新补丁：`{archive_path}`\n\n大小：{receipt['size']:,}字节。\n\nSHA256：`{receipt['sha256']}{_ptp_config.value('text_data_fb7975f940')}"
    status_path.write_text(status, 'utf-8')
    (REPORT / '阶段状态.md').write_text(status, 'utf-8')
    assert sha(old_zip.read_bytes()) == OLD_ZIP_SHA
    record(f"v0.1.3界面修订已交付：{archive_path}；{receipt['size']}字节，SHA256 {receipt['sha256']}。指定参考布局、实际EXE窗口、隔离多分段应用及最终ZIP验证通过；游戏资源/补丁核心不变，旧版保留，未清理。")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
