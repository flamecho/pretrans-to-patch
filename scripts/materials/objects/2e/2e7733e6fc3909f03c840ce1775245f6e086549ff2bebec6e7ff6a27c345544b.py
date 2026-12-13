"""Assemble a new patch-only ZIP after independent ISO and EXE checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import shutil
import sys
import zipfile
from intake import WORK, REPORT, SOURCE, record
SKILL = Path(_ptp_config.value('input_2da9888551'))
STAGE = WORK / 'build/release_v0.1.1'
DEST = Path(_ptp_config.value('input_490db647dc'))
ZIP = DEST / 'スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_v0.1.1.zip'
EXE_NAME = 'STARDUST_LOVERS_简体中文补丁.exe'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load_tool(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    assert not STAGE.exists() and (not ZIP.exists()), 'Keep previous candidates and releases'
    final = json.loads((REPORT / '最终ISO独立回读_v1.json').read_text('utf-8'))
    embedded_check = json.loads((REPORT / '补丁工具嵌入核验_v1.json').read_text('utf-8'))
    install = json.loads((REPORT / '补丁工具运行与安装核验_v1.json').read_text('utf-8'))
    assert final['status'] == 'PASS_STATIC_ISO_AND_PATCHER'
    assert install['install']['exit_code'] == 0 and install['gui']['actual_tk_window']
    assert final['raw_bytes']['target_sha256'] == install['install']['sha256']
    assert sha((WORK / 'build/patcher_dist' / EXE_NAME).read_bytes()) == embedded_check['sha256']
    STAGE.mkdir()
    source_stage = WORK / 'build/release_inputs'
    for name in ['使用说明.txt', '字体许可_OFL.txt', '译库许可_CC_BY_NC_ND_4.0.txt', '译库原始说明.txt']:
        shutil.copyfile(source_stage / name, STAGE / name)
    shutil.copyfile(WORK / 'build/patcher_dist' / EXE_NAME, STAGE / EXE_NAME)
    runtime = Path(sys.base_prefix)
    licenses = {'运行库许可_Python.txt': runtime / 'LICENSE.txt', '运行库许可_Python及第三方.html': runtime / 'Doc/html/license.html', '运行库许可_TclTk.txt': runtime / 'tcl/tk8.6/license.terms', '打包工具许可_PyInstaller.txt': runtime / 'Lib/site-packages/pyinstaller-6.22.3.dist-info/licenses/COPYING.txt'}
    for name, path in licenses.items():
        shutil.copyfile(path, STAGE / name)
    shutil.copyfile(REPORT.parent / '字体预览/标点横画修订_v0.1.1_preview1/标点与横画_调整前后.png', STAGE / '字体对比_已确认修订.png')
    shutil.copyfile(REPORT / '字体预览/最终资源排版回读_v1.png', STAGE / '字体效果_最终资源示意.png')
    release = json.loads((source_stage / '发布信息.json').read_text('utf-8'))
    release['released_at'] = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    release['source_filename'] = SOURCE.name
    release['patcher'] = {'filename': EXE_NAME, 'size': embedded_check['size'], 'sha256': embedded_check['sha256'], 'embedded_payload_identity_verified': True, 'self_check_passed': True, 'actual_gui_startup_and_normal_close_verified': True, 'iso_generation_test': 'final EXE --apply in isolated output directory', 'iso_generation_passed': True, 'refusal_tests_passed': [r['case'] for r in final['refusal_tests']['cases']]}
    release['static_checks'].update({'final_iso_actually_generated_and_hashed': True, 'independent_iso_reader': 'pycdlib 1.22.0', 'all_iso_record_lbas_sizes_flags_preserved': True, 'outside_four_authorized_ranges_identical_bytes': final['raw_bytes']['outside_ranges_unchanged_bytes'], 'ordinary_scripts_reparsed': 154, 'special_script_tables_unchanged': 9, 'instructions_preserved': 116482, 'branches_preserved': 2882, 'string_references_verified': 41100, 'untranslated_pool_slots_preserved': True, 'final_iso_font_members_verified': 94, 'native_pack_lookup_crc_lzss_members': 94, 'original_boot_bin_is_zero_placeholder_preserved': True, 'final_iso_encrypted_eboot_decrypted_identity': True, 'no_game_emulator_or_hardware_started': True})
    release['evidence_reports'] = ['最终ISO独立回读_v1.json', '补丁工具嵌入核验_v1.json', '补丁工具运行与安装核验_v1.json', '原生PACK与LZSS核验_v1.json', '原生消息与字宽核验_v1.json', '完整修订字库核验.json', '修订基线与批准样字回读.json', '换行修订核验.json']
    (STAGE / '发布信息.json').write_text(json.dumps(release, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    readme = (STAGE / '使用说明.txt').read_text('utf-8-sig')
    readme += _ptp_config.value('text_data_9c52aca9d0')
    (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
    files = sorted(STAGE.iterdir(), key=lambda p: p.name)
    sums = ''.join((f'{sha(p.read_bytes())}  {p.name}\n' for p in files))
    (STAGE / 'SHA256SUMS.txt').write_text(sums, 'utf-8')
    DEST.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.iterdir(), key=lambda p: p.name):
            assert path.is_file()
            archive.write(path, path.name)
    bundle_check = load_tool('verify_release_bundle_zip').verify_bundle(ZIP, STAGE)
    checker = json.loads((WORK / 'pyinstaller_check_manifest.json').read_text('utf-8'))
    packaged_readback = WORK / 'build/packaged_exe_readback_v1'
    packaged_readback.mkdir()
    with zipfile.ZipFile(ZIP) as archive:
        packaged_exe = packaged_readback / EXE_NAME
        packaged_exe.write_bytes(archive.read(EXE_NAME))
        expected_names = set(archive.namelist()) - {'SHA256SUMS.txt'}
        checksums = {}
        for line in archive.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            assert name not in checksums and sha(archive.read(name)) == digest
            checksums[name] = digest
        assert set(checksums) == expected_names
        assert not any((n.lower().endswith(('.iso', '.elf', '.nsp', '.xci', '.sqlite')) for n in archive.namelist()))
    packaged_exe_check = load_tool('verify_pyinstaller_payloads').verify(packaged_exe, checker)
    assert packaged_exe_check['sha256'] == embedded_check['sha256']
    final_hash = sha(ZIP.read_bytes())
    bundle_check.update({'archive_size': ZIP.stat().st_size, 'archive_sha256': final_hash, 'checksum_manifest_complete': True, 'packaged_exe_check': packaged_exe_check, 'tested_exe_identity': True, 'runtime_tested': False})
    (REPORT / '最终补丁ZIP回读_v0.1.1.json').write_text(json.dumps(bundle_check, ensure_ascii=False, indent=2), 'utf-8')
    receipt = {'archive': str(ZIP), 'size': ZIP.stat().st_size, 'sha256': final_hash, 'runtime_tested': False, 'source_unchanged': True, 'cleanup_performed': False}
    (REPORT / '交付清单_v0.1.1.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), 'utf-8')
    (REPORT / '最终交付报告_v0.1.1.md').write_text(f"# STARDUST LOVERS PSP 简体中文汉化补丁 v0.1.1\n\n状态：静态及补丁安装工具验证完成，游戏运行待用户验证（`runtime_tested: false`）。\n\n交付ZIP：`{ZIP}`\n\n大小：{ZIP.stat().st_size:,} 字节。\n\nSHA256：`{final_hash}`\n\n支持原版：`{SOURCE}`；编号ULJM-06007，大小1,677,000,704字节。\n\n原版SHA256：`{release['source_sha256']}`\n\n汉化ISO预期及实际隔离生成SHA256：`{release['patched_iso_sha256']}{_ptp_config.value('text_data_e1f108c97f')}", 'utf-8')
    status = REPORT / '阶段状态.md'
    backup = REPORT / '阶段状态_修订构建前历史.md'
    assert not backup.exists()
    if status.exists():
        shutil.copyfile(status, backup)
    status.write_text(f"{_ptp_config.value('text_data_fc98e641c6')}{ZIP}`\n\nSHA256：`{final_hash}{_ptp_config.value('text_data_7af01f8f90')}", 'utf-8')
    record(f'v0.1.1静态验证补丁已正式交付：{ZIP}；{ZIP.stat().st_size}字节，SHA256 {final_hash}。最终ZIP逐文件及内嵌EXE差分回读通过，更新最终报告与阶段状态。游戏未运行、待用户验证；本作未清理。')
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
