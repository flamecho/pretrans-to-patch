"""Stage a patch-only Water release, then test the EXE actually read from its ZIP."""
from __future__ import annotations
import _ptp_source_config_b76081052e as _ptp_config
import argparse
from datetime import datetime
from importlib import metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
import package_water as base
FONT_ROOT = Path(_ptp_config.value('input_c28be45d49'))
STAGE = base.OWN / 'release_stage'
PYTHON_ROOT = Path(sys.executable).parent

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def stage(details_path):
    details = read(details_path)
    assert details['runtime_tested'] is False and details['game_launched'] is False
    assert details['font_missing_glyphs'] == 0
    assert details['layout_flat_text_identical'] is True
    assert details['native_verified'] is True
    for evidence in details['native_verification_references']:
        assert base.sha_file(evidence['path']) == evidence['sha256'], 'Final validation evidence drifted'
    initial = read(base.REPORT / 'native-input-freeze.json')
    for expected in initial['replacements'].values():
        source = Path(expected['path'])
        assert source.stat().st_size == expected['size'] and base.sha_file(source) == expected['sha256'], 'Native input changed after EXE build'
    assert not STAGE.exists(), 'Keep existing candidates; explicitly version a revised stage'
    STAGE.mkdir()
    source = base.PROJECT
    exe = source / 'dist' / base.EXE_NAME
    shutil.copy2(exe, STAGE / base.EXE_NAME)
    shutil.copy2(FONT_ROOT / 'LICENSE.txt', STAGE / 'FONT_LICENSE.txt')
    shutil.copy2(base.WORK / 'donor/LICENSE', STAGE / 'TRANSLATION_LICENSE.txt')
    shutil.copy2(base.WORK / 'donor/说明.txt', STAGE / '译库原始说明.txt')
    shutil.copy2(PYTHON_ROOT / 'LICENSE.txt', STAGE / 'PYTHON_LICENSE.txt')
    shutil.copy2(PYTHON_ROOT / 'tcl/tk8.6/license.terms', STAGE / 'TCL_TK_LICENSE.txt')
    distribution = metadata.distribution('pyinstaller')
    copying = Path(distribution.locate_file(next((path for path in distribution.files if path.name == 'COPYING.txt' and 'licenses' in path.parts))))
    assert copying.exists()
    shutil.copy2(copying, STAGE / 'PYINSTALLER_LICENSE.txt')
    manifest = read(source / 'manifest.json')
    config = read(source / 'patcher_config.json')
    intake = read(base.ROOT_REPORT / 'source-intake.json')
    build_provenance = read(source / 'build_provenance.json')
    gui = read(base.REPORT / 'exe-gui.json')
    assert gui['mapped'] and gui['all_widgets_fit'] and (gui['title'] == base.TITLE)
    assert config['payload_sha256'] == base.sha_file(source / 'payload.zip')
    original = [{'path': row['path'], 'size': row['size'], 'sha256': row['source_sha256']} for row in manifest['files']]
    (STAGE / '原版内部文件清单.json').write_text(json.dumps(original, ensure_ascii=False, indent=2), encoding='utf-8')
    public = {'game': "Solomon's Ring ～水の章～", 'disc_id': 'ULJM06203', 'release_date': '2026-12-07', 'installer': base.EXE_NAME, 'installer_sha256': base.sha_file(exe), 'payload_sha256': config['payload_sha256'], 'original_iso_sha256_informational_only': intake['iso']['sha256'], 'identity_rule': manifest['identity_rule'], 'source_files': len(manifest['files']), 'changed_files': [row for row in manifest['files'] if row['source_sha256'] != row['target_sha256']], 'segments': len(manifest['segments']), 'default_output': 'source parent / source stem + _简体中文.iso', 'original_preserved': True, 'whole_iso_hash_is_compatibility_gate': False, **details}
    (STAGE / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    provenance = {'source_iso': intake['iso'], 'translation_archive': intake['donor'], 'translation': {'field': 'artificialtrans.machineTrans.rengong', 'declared_source': 'DeepSeek-V4.1-Flash unproofread machine translation, per supplied 说明.txt', 'license': 'CC BY-NC-ND 4.0', 'purpose': 'User-requested local private adaptation; no public redistribution permission inferred', 'supplements': 'Direct assistant supplements and targeted corrections; no external translation API', 'full_human_proofread': False}, 'font': read(FONT_ROOT / 'provenance.json'), 'patcher_template': build_provenance, 'patcher_template_sources': read(base.REPORT / 'template-source-manifest.json'), 'patcher_build': {'python': sys.version, 'pyinstaller': metadata.version('pyinstaller'), 'runtime_libraries': 'Python standard library and bundled Tcl/Tk only; pycdlib is validation-only and not bundled'}, 'runtime_tested': False}
    (STAGE / '来源与许可说明.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    with zipfile.ZipFile(STAGE / '补丁工具源码.zip', 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in ('patcher.py', 'iso_files.py', 'patcher_config.json', 'payload.zip', 'build_windows.py'):
            archive.write(source / name, name)
        archive.writestr('README.txt', _ptp_config.value('text_data_befbde6d0e'))
    if (preview := details.get('font_preview')):
        path = Path(preview)
        assert path.is_file()
        shutil.copy2(path, STAGE / '最终字库预览.png')
    count = details['nonempty_messages']
    ui_count = details['visible_ui_rows']
    font_count = details['font_repertoire']
    (STAGE / '使用说明.txt').write_text(f"Solomon's Ring ～水之章～ PSP 简体中文补丁\n\n使用方法\n1. 完整解压本ZIP，运行 {base.EXE_NAME}{_ptp_config.value('text_data_af3e665d0f')}{count}条非空剧情/选项消息，另处理{ui_count}{_ptp_config.value('text_data_dfb20f5b87')}{font_count}字符，缺字0。\n图片文字按要求不译；具体范围与证据见release_manifest.json。\n\n原盘与dump兼容\n核对全部{len(manifest['files'])}{_ptp_config.value('text_data_afd875c3b7')}{intake['iso']['sha256']}\n", encoding='utf-8-sig')
    summary = {'font': read(base.ROOT_REPORT / 'font-build.json'), 'gui': gui, 'native_verification_references': details.get('native_verification_references', []), 'runtime_tested': False, 'game_launched': False, 'final_packaged_application_evidence': 'Retained in project agent_package reports after sealing this ZIP; exact EXE SHA256 is release_manifest.json'}
    (STAGE / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{base.sha_file(p)}  {p.name}\n' for p in sorted(STAGE.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt')), encoding='utf-8')
    base.save('stage-record.json', {'stage': str(STAGE), 'details_path': str(details_path), 'details_sha256': base.sha_file(details_path), 'exe_sha256': base.sha_file(exe), 'runtime_tested': False})
    base.progress('正式说明、许可、来源、内部文件清单及可重建源码已整理；等待项目最终核验批准后封ZIP并使用读回的实际EXE做全套应用。')

def seal():
    assert STAGE.is_dir()
    archive = base.OWN / 'Solomon_Ring_Water_PSP_简体中文补丁_20261207.zip'
    assert not archive.exists()
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for path in sorted(STAGE.iterdir()):
            assert path.is_file()
            output.write(path, path.name)
    base.save('sealed-zip-verification.json', base.helper('verify_release_bundle_zip').verify_bundle(archive, STAGE))
    readback = base.OWN / ('sealed_readback' + ('_' + base.REVISION if base.REVISION else ''))
    readback.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as package:
        package.extractall(readback)
    for line in (readback / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        assert base.sha_file(readback / name) == digest
    exe = readback / base.EXE_NAME
    with zipfile.ZipFile(readback / '补丁工具源码.zip') as source_package:
        names = ('patcher.py', 'iso_files.py', 'patcher_config.json', 'payload.zip', 'build_windows.py')
        assert source_package.testzip() is None
        assert set(source_package.namelist()) == {*names, 'README.txt'}
        assert len(source_package.namelist()) == len(names) + 1
        for name in names:
            assert source_package.read(name) == (base.PROJECT / name).read_bytes()
    base.save('sealed-source-verification.json', {'status': 'PASS', 'source_zip_sha256': base.sha_file(readback / '补丁工具源码.zip'), 'members': [*names, 'README.txt'], 'sources_payload_and_config_equal_to_build': True})
    embedded = base.helper('verify_pyinstaller_payloads').verify(exe, read(base.PROJECT / 'pyinstaller_check_manifest.json'))
    base.save('sealed-exe-embedded.json', embedded)
    base.run_exe(exe, ['--self-check'], 'sealed-exe-self-check')
    gui_report = base.REPORT / 'sealed-exe-gui.json'
    subprocess.run([str(exe), '--gui-self-test', str(gui_report)], check=True, timeout=60)
    gui = read(gui_report)
    assert gui['mapped'] and gui['all_widgets_fit'] and gui['payload_checked']
    base.verify(exe=exe, label='sealed')
    verification_script = base.WORK / 'agent_text/verify_final_iso.py'
    verification_script_sha = base.sha_file(verification_script)
    all_layouts = read(base.REPORT / 'sealed-all-layouts.json')
    title_results = []
    for case in all_layouts['cases']:
        report = base.REPORT / ('sealed-' + case['case'] + '-native-readback.json')
        assert not report.exists()
        subprocess.run([sys.executable, '-X', 'utf8', str(verification_script), '--iso', case['output'], '--report', str(report)], check=True, timeout=600)
        result = read(report)
        assert result['success'] is True and result['layout_flat_text_identical'] is True
        assert result['native_cpu_report_present'] is True
        title_results.append({'case': case['case'], 'report': str(report), 'sha256': base.sha_file(report), 'output_iso_sha256': case['sha256'], 'data_sha256': result['data_sha256'], 'eboot_sha256': result['eboot_sha256']})
        base.progress(f"最终包{case['case']}输出经独立游戏资源读取器验证，正文/UI/字库和同hash CPU报告绑定通过。")
    assert base.sha_file(verification_script) == verification_script_sha
    base.save('sealed-game-specific-readback.json', {'status': 'PASS', 'verifier': str(verification_script), 'verifier_sha256': verification_script_sha, 'cases': title_results, 'runtime_tested': False})
    base.negatives(exe=exe, label='sealed')
    final = {'status': 'PASS_PATCH_ONLY_SEALED_APPLICATION', 'archive': str(archive), 'bytes': archive.stat().st_size, 'sha256': base.sha_file(archive), 'exe_sha256': base.sha_file(exe), 'three_layouts_passed': True, 'eight_negative_cases_rejected': True, 'runtime_tested': False, 'game_launched': False, 'cleanup_performed': False, 'ready_for_owner_delivery': True}
    base.save('sealed-final.json', final)
    base.progress(f"最终ZIP实际EXE三种布局应用、8类拒绝和独立读取全部通过；待root复制到指定PSP成品目录。ZIP {final['bytes']}字节，SHA256 {final['sha256']}。")
    print(json.dumps(final, ensure_ascii=False, indent=2))

def main():
    global STAGE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'seal'))
    parser.add_argument('--details', type=Path)
    parser.add_argument('--revision', default='')
    args = parser.parse_args()
    base.select_revision(args.revision)
    if base.REVISION:
        STAGE = base.OWN / ('release_stage_' + base.REVISION)
    if args.action == 'stage':
        if not args.details:
            parser.error('stage requires --details from project owner')
        stage(args.details)
    else:
        seal()
if __name__ == '__main__':
    main()
