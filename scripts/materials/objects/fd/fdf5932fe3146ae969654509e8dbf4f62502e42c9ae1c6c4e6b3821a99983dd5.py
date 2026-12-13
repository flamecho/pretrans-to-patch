"""Seal, reread and actually apply the delivered native Wind patch package."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from resume_intake import WORK, REPORT, save, progress
from verify_release_wind import helper
DELIVERY = Path(_ptp_config.value('input_6154eea69a'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    stage = WORK / 'build/release'
    exe_name = 'Solomon_Ring_Wind_SC_Patcher.exe'
    exe = stage / exe_name
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    gui = json.loads((REPORT / 'patcher-gui-verification.json').read_text(encoding='utf-8'))
    assert gui['mapped'] and gui['visible_buttons'] == 2 and gui['payload_checked']
    public.update(installer_sha256=sha(exe), installer_gui_checked=True, display_title=gui['title'], default_output='same parent / source stem + _简体中文.iso')
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copy2(REPORT / '字体预览/最终字库与地之章一致性.png', stage / '最终字库预览.png')
    summary = {'runtime_tested': False, 'game_launched': False, 'font_selected_by_user': 'Same final font as Earth', 'font': {k: v for k, v in json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8')).items() if k not in ('halfwidth_records', 'additional_wind_glyphs')}, 'resources': json.loads((REPORT / 'independent-resource-verification.json').read_text(encoding='utf-8')), 'native_scalar_cpu': json.loads((REPORT / 'native-cpu-verification.json').read_text(encoding='utf-8')), 'native_conversion_cpu': json.loads((REPORT / 'native-ccc-verification.json').read_text(encoding='utf-8')), 'layout': json.loads((REPORT / 'layout-build-audit.json').read_text(encoding='utf-8')), 'gui': gui, 'final_application_evidence': 'Final ZIP is reopened and its EXE is applied to canonical and synthetic alternate-layout ISOs; resulting hashes and reports are retained in the task report directory, outside this sealed archive.', 'known_limits': ['Donor declares unproofread machine translation; full human proofreading not claimed', 'Image-contained text excluded by request', 'No game/emulator/hardware boot or GPU display test']}
    (stage / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    readme = (stage / '使用说明.txt').read_text(encoding='utf-8-sig')
    readme = readme.replace(_ptp_config.value('original_text_ece9e0b80a'), _ptp_config.value('replacement_text_02fbfda2f4'))
    (stage / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    python_license = Path(sys.executable).parent / 'LICENSE.txt'
    if python_license.is_file():
        shutil.copy2(python_license, stage / 'PYTHON_LICENSE.txt')
    import PyInstaller
    pyinstaller_license = Path(PyInstaller.__file__).parent / 'COPYING.txt'
    if pyinstaller_license.is_file():
        shutil.copy2(pyinstaller_license, stage / 'PYINSTALLER_LICENSE.txt')
    (stage / 'SHA256SUMS.txt').write_text('\n'.join((f'{sha(path)}  {path.name}' for path in sorted(stage.iterdir()) if path.is_file() and path.name != 'SHA256SUMS.txt')) + '\n', encoding='utf-8')
    DELIVERY.mkdir(parents=True, exist_ok=True)
    archive_path = DELIVERY / 'Solomon_Ring_Wind_PSP_简体中文补丁_20261206.zip'
    if archive_path.exists():
        archive_path = DELIVERY / ('Solomon_Ring_Wind_PSP_简体中文补丁_20261206_' + datetime.now().strftime('%H%M%S') + '.zip')
    assert not archive_path.exists()
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(stage.iterdir()):
            assert path.is_file()
            archive.write(path, path.name)
    save('final-zip-verification.json', helper('verify_release_bundle_zip').verify_bundle(archive_path, stage))
    readback = WORK / 'build/final-package-readback'
    if readback.exists():
        readback = WORK / 'build' / ('final-package-readback-' + datetime.now().strftime('%H%M%S'))
    readback.mkdir()
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(readback)
    for line in (readback / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        assert sha(readback / name) == expected
    embedded = json.loads((REPORT / 'patcher-embedded-manifest.json').read_text(encoding='utf-8'))
    save('final-packaged-exe-verification.json', helper('verify_pyinstaller_payloads').verify(readback / exe_name, embedded))
    pending = {'archive': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'status': 'sealed_package_application_verification_in_progress', 'runtime_tested': False}
    save('sealed-release-status.json', pending)
    progress(f'最终ZIP已生成并独立回读：{archive_path.name}；CRC、成员白名单、全部SHA256、EXE内嵌差分及GUI依赖均一致。继续用最终包EXE测试两种ISO，当前尚未标为验证完成。')
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    canonical_source = Path(intake['iso']['path'])
    canonical_output = readback / '原盘验证_简体中文.iso'
    subprocess.run([str(readback / exe_name), '--apply', str(canonical_source), str(canonical_output), '--report', str(REPORT / 'final-canonical-application.json')], check=True, timeout=180)
    assert sha(canonical_output) == public['canonical_output_sha256']
    canonical_result = json.loads((REPORT / 'final-canonical-application.json').read_text(encoding='utf-8'))
    canonical_ranges = [{'id': m['path'], 'offset': canonical_result['iso_member_locations'][m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    save('final-canonical-fixed-layout.json', helper('verify_fixed_layout').verify(canonical_source, canonical_output, {'source_sha256': intake['iso']['sha256'], 'regions': canonical_ranges}))
    subprocess.run([_ptp_config.value('input_b2a9978883'), '-X', 'utf8', str(WORK / 'verify_wind_resources.py'), '--iso', str(canonical_output), '--report', 'final-iso-resources-verification.json'], check=True, timeout=90)
    fixture = json.loads((REPORT / 'dump-compatibility-fixture.json').read_text(encoding='utf-8'))
    alternate_source = Path(fixture['path'])
    alternate_output = alternate_source.with_name(alternate_source.stem + '_简体中文.iso')
    assert not alternate_output.exists()
    subprocess.run([str(readback / exe_name), '--apply', str(alternate_source), '--report', str(REPORT / 'final-alternate-application.json')], check=True, timeout=180)
    alternate_result = json.loads((REPORT / 'final-alternate-application.json').read_text(encoding='utf-8'))
    assert Path(alternate_result['output']) == alternate_output
    alternate_ranges = [{'id': m['path'], 'offset': alternate_result['iso_member_locations'][m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    save('final-alternate-fixed-layout.json', helper('verify_fixed_layout').verify(alternate_source, alternate_output, {'source_sha256': fixture['sha256'], 'regions': alternate_ranges}))
    assert sha(alternate_source) == fixture['sha256'] and sha(canonical_source) == intake['iso']['sha256']
    compatibility = {**fixture, 'final_package_application_pending': False, 'final_package_applied': True, 'different_whole_iso_size_and_hash_accepted': True, 'different_member_offsets_accepted': True, 'raw_iso_outside_two_game_files_unchanged': True, 'default_output_name_verified': True, 'canonical_output_bytes': canonical_output.stat().st_size, 'alternate_output_bytes': alternate_output.stat().st_size, 'original_source_preserved': True}
    save('dump-compatibility-final.json', compatibility)
    final = {'status': 'STATIC_AND_PACKAGED_APPLICATION_PASS_RUNTIME_NOT_TESTED', 'archive': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'installer_sha256': sha(readback / exe_name), 'payload_sha256': public['payload_sha256'], 'canonical_output_sha256': sha(canonical_output), 'canonical_output_iso': str(canonical_output), 'alternate_output_sha256': sha(alternate_output), 'final_zip_members': len(list(stage.iterdir())), 'canonical_and_alternate_package_application_pass': True, 'original_iso_preserved': True, 'messages': 10690, 'shared_rows': 192, 'font': 'Source Han Sans SC Medium500, same as accepted Earth', 'font_repertoire': public['font_repertoire'], 'font_missing_glyphs': 0, 'layout_flat_text_identical': True, 'full_human_proofread': False, 'runtime_tested': False, 'cleanup_performed': False}
    save('最终交付.json', final)
    save('sealed-release-status.json', final)
    (DELIVERY / (archive_path.name + '.sha256')).write_text(f"{final['sha256']}  {archive_path.name}\n", encoding='utf-8')
    state = json.loads((REPORT / '当前状态.json').read_text(encoding='utf-8'))
    state.update(updated=datetime.now().astimezone().isoformat(timespec='seconds'), phase='delivered_static_and_packaged_application_verified', translation_frozen=True, release_built=True, release_path=str(archive_path), final_release=final, final_font_repertoire=public['font_repertoire'], runtime_tested=False, next_steps=['User checks game boot, gameplay, menus, names and typography; no game/emulator was launched by agent'])
    save('当前状态.json', state)
    report = f"# Solomon's Ring 风之章 PSP 简体中文补丁交付\n\n## 成品\n\n- 补丁：`{archive_path}`\n- 大小：{final['bytes']:,} 字节；SHA256：`{final['sha256']}`\n- 补丁工具：`{exe_name}{_ptp_config.value('text_data_c8eea8d673')}{canonical_output}{_ptp_config.value('text_data_6ce7dcb284')}{final['canonical_output_sha256']}{_ptp_config.value('input_1df6fca53d')}"
    (REPORT / '最终交付说明.md').write_text(report, encoding='utf-8')
    progress(f"风之章汉化补丁已交付：{archive_path}；{final['bytes']}字节，SHA256 {final['sha256']}。最终包EXE原盘及重排ISO应用、范围外字节和资源回读均通过；字体同地之章。未运行游戏，原始资料和旧成品保留。")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
