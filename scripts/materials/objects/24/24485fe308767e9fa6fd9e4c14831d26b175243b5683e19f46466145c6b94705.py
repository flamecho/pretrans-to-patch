"""Seal the Fire release and test the actual packaged EXE on two ISO layouts."""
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
from verify_release_fire import helper
DELIVERY = Path(_ptp_config.value('input_92d1da9d88'))
FONT_PY = _ptp_config.value('input_5c2cac32ef')
PACKAGE_PY = _ptp_config.value('input_1f2d5fabee')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(name):
    return json.loads((REPORT / name).read_text(encoding='utf-8'))

def main():
    stage = WORK / 'build/release'
    exe_name = 'Solomon_Ring_Fire_SC_Patcher.exe'
    gui = load('patcher-gui-verification.json')
    assert gui['mapped'] and gui['visible_buttons'] == 2 and gui['payload_checked']
    assert gui['title'] == "Solomon's Ring ～火之章～ 简体中文补丁"
    independent = load('agent_text/final-iso-native-precheck.json')
    assert independent['success'] is True
    native = load('agent_native/final-native-verification.json')
    assert native['archive']['all_others_byte_identical'] is True
    assert native['archive']['all_offsets_2048_aligned'] is True
    assert native['elf']['encrypted_decrypted_readback_exact'] is True
    assert native['cpu']['all_glyph_lookups'] == 2427
    assert native['cpu']['default_name_chinese_verified'] is True
    assert len(native['cpu']['nonzero_relocated_initialization']) == 3
    assert len(native['cpu']['negative_controls_rejected']) == 2
    assert native['ccc']['actual_sjis_utf8_utf16_cases'] == 280
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    public.update(installer_sha256=sha(stage / exe_name), installer_gui_checked=True, display_title=gui['title'], default_output='same parent / original source stem + _简体中文.iso')
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copy2(REPORT / '字体预览/最终字库与地之章一致性.png', stage / '最终字库预览.png')
    font = load('font-build.json')
    resource = load('resource-build.json')
    summary = {'runtime_tested': False, 'game_launched': False, 'font': {k: v for k, v in font.items() if k not in ('halfwidth_records', 'additional_fire_glyphs')}, 'resources': independent, 'native_scalar': native, 'layout': load('layout-build-audit.json'), 'gui': gui, 'native_compatibility': {'sector_alignment_preserved': 2048, 'alias_members': resource.get('archive_alias_members', []), 'elf_bss_and_total_length_preserved': True, 'font_init_and_relocations_checked': True}, 'final_application_evidence': 'Final ZIP EXE is applied to canonical and same-content alternate-layout ISOs; evidence is retained outside this sealed ZIP.', 'known_limits': ['Supplied donor explicitly declares unproofread machine translation; full human proofreading not claimed', 'Image-contained text excluded by request', 'No game, emulator or hardware boot/GPU test']}
    (stage / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    for src, name in ((Path(sys.executable).parent / 'LICENSE.txt', 'PYTHON_LICENSE.txt'),):
        if src.is_file():
            shutil.copy2(src, stage / name)
    import PyInstaller
    license = Path(PyInstaller.__file__).parent / 'COPYING.txt'
    if license.is_file():
        shutil.copy2(license, stage / 'PYINSTALLER_LICENSE.txt')
    (stage / 'SHA256SUMS.txt').write_text(''.join((f'{sha(p)}  {p.name}\n' for p in sorted(stage.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt')), encoding='utf-8')
    DELIVERY.mkdir(parents=True, exist_ok=True)
    archive_path = DELIVERY / 'Solomon_Ring_Fire_PSP_简体中文补丁_20261207.zip'
    if archive_path.exists():
        archive_path = DELIVERY / ('Solomon_Ring_Fire_PSP_简体中文补丁_20261207_' + datetime.now().strftime('%H%M%S') + '.zip')
    assert not archive_path.exists()
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(stage.iterdir()):
            assert path.is_file()
            z.write(path, path.name)
    save('final-zip-verification.json', helper('verify_release_bundle_zip').verify_bundle(archive_path, stage))
    readback = WORK / 'build' / ('final-package-readback-' + datetime.now().strftime('%H%M%S'))
    readback.mkdir()
    with zipfile.ZipFile(archive_path) as z:
        z.extractall(readback)
    for line in (readback / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        assert sha(readback / name) == expected
    embedded = load('patcher-embedded-manifest.json')
    save('final-packaged-exe-verification.json', helper('verify_pyinstaller_payloads').verify(readback / exe_name, embedded))
    save('sealed-release-status.json', {'archive': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'status': 'sealed_package_application_verification_in_progress', 'runtime_tested': False})
    progress('火之章最终ZIP已封装并回读CRC/全部SHA256/EXE内嵌差分；继续用最终包EXE实际生成两种布局的ISO，尚未标记交付验证完成。')
    intake = load('source-intake.json')
    canonical_source = Path(intake['iso']['path'])
    canonical_output = readback / (canonical_source.stem + '_简体中文.iso')
    subprocess.run([str(readback / exe_name), '--apply', str(canonical_source), str(canonical_output), '--report', str(REPORT / 'final-canonical-application.json')], check=True, timeout=180)
    assert sha(canonical_output) == public['canonical_output_sha256']
    canonical = load('final-canonical-application.json')
    regions = [{'id': m['path'], 'offset': canonical['iso_member_locations'][m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    save('final-canonical-fixed-layout.json', helper('verify_fixed_layout').verify(canonical_source, canonical_output, {'source_sha256': intake['iso']['sha256'], 'regions': regions}))
    verifier = WORK / 'agent_text/verify_final_iso.py'
    subprocess.run([PACKAGE_PY, '-X', 'utf8', str(verifier), '--iso', str(canonical_output), '--report', str(REPORT / 'agent_text/final-iso-canonical.json')], check=True, timeout=180)
    fixture = load('dump-compatibility-fixture.json')
    alternate_source = Path(fixture['path'])
    alternate_output = alternate_source.with_name(alternate_source.stem + '_简体中文.iso')
    assert not alternate_output.exists()
    subprocess.run([str(readback / exe_name), '--apply', str(alternate_source), '--report', str(REPORT / 'final-alternate-application.json')], check=True, timeout=180)
    alternate = load('final-alternate-application.json')
    assert Path(alternate['output']) == alternate_output
    regions = [{'id': m['path'], 'offset': alternate['iso_member_locations'][m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    save('final-alternate-fixed-layout.json', helper('verify_fixed_layout').verify(alternate_source, alternate_output, {'source_sha256': fixture['sha256'], 'regions': regions}))
    subprocess.run([PACKAGE_PY, '-X', 'utf8', str(verifier), '--iso', str(alternate_output), '--report', str(REPORT / 'agent_text/final-iso-alternate.json')], check=True, timeout=180)
    assert sha(canonical_source) == intake['iso']['sha256'] and sha(alternate_source) == fixture['sha256']
    compatibility = {**fixture, 'final_package_application_pending': False, 'final_package_applied': True, 'different_whole_iso_size_and_hash_accepted': True, 'different_member_offsets_accepted': True, 'raw_iso_outside_two_game_files_unchanged': True, 'default_output_name_verified': True, 'original_source_preserved': True}
    save('dump-compatibility-final.json', compatibility)
    final = {'status': 'STATIC_AND_PACKAGED_APPLICATION_PASS_RUNTIME_NOT_TESTED', 'archive': str(archive_path), 'bytes': archive_path.stat().st_size, 'sha256': sha(archive_path), 'installer_sha256': sha(readback / exe_name), 'payload_sha256': public['payload_sha256'], 'canonical_output_sha256': sha(canonical_output), 'canonical_output_iso': str(canonical_output), 'alternate_output_sha256': sha(alternate_output), 'final_zip_members': len(list(stage.iterdir())), 'canonical_and_alternate_package_application_pass': True, 'original_iso_preserved': True, 'messages': 11749, 'compiled_ui_rows': 140, 'font': 'Source Han Sans SC Medium500, same accepted Earth/Wind glyphs', 'font_repertoire': 2475, 'font_missing_glyphs': 0, 'layout_flat_text_identical': True, 'full_human_proofread': False, 'runtime_tested': False, 'cleanup_performed': False}
    save('最终交付.json', final)
    save('sealed-release-status.json', final)
    (DELIVERY / (archive_path.name + '.sha256')).write_text(f"{final['sha256']}  {archive_path.name}\n", encoding='utf-8')
    state = load('当前状态.json')
    state.update(phase='delivered_static_and_packaged_application_verified', release_built=True, release_path=str(archive_path), final_release=final, runtime_tested=False, next='User game runtime acceptance; no game/emulator launched by agent')
    save('当前状态.json', state)
    text = f"# Solomon's Ring 火之章 PSP 简体中文补丁交付\n\n## 成品\n\n- 补丁：`{archive_path}`\n- 大小：{final['bytes']:,}字节；SHA256：`{final['sha256']}`\n- 工具：`{exe_name}{_ptp_config.value('text_data_4f92ea13d1')}"
    (REPORT / '最终交付说明.md').write_text(text, encoding='utf-8')
    progress(f"火之章汉化补丁完成：{archive_path}；{final['bytes']}字节，SHA256 {final['sha256']}；最终包EXE在原盘/重排ISO应用、全部资源回读与范围外字节检查均通过。runtime_tested=false，原始资料/旧成品保留。")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
