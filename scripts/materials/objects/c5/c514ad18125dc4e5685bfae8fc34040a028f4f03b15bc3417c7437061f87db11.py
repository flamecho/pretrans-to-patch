"""Reopen the delivery ZIP, apply its actual EXE, and verify the resulting ISO."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import zipfile
import pycdlib
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_6180719183'))
SKILL = Path(_ptp_config.value('input_206ad1fa22'))
DELIVERY = Path(_ptp_config.value('input_d647c25b0a'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def helper(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def write_report(name, result):
    (REPORT / name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_e776ba52b7'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp} [Solomon 地 PSP] {text}\n')

def iso_directory(path):
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    result = []
    for root, dirs, files in iso.walk(iso_path='/'):
        for name in files:
            full = root.rstrip('/') + '/' + name
            record = iso.get_record(iso_path=full)
            assert not record.file_flags & 128, 'Multi-extent source unsupported'
            assert record.file_unit_size == 0 and record.interleave_gap_size == 0
            result.append({'path': full, 'lba': record.extent_location(), 'bytes': record.data_length})
    iso.close()
    return sorted(result, key=lambda r: r['path'])

def main():
    stage = WORK / 'build/release'
    exe = stage / 'Solomon_Ring_Earth_SC_Patcher.exe'
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    gui = json.loads((REPORT / 'patcher-gui-verification.json').read_text(encoding='utf-8'))
    assert gui['mapped'] and gui['visible_buttons'] == 3 and gui['payload_checked']
    embedded_manifest = {'embedded_payloads': {'patch.srd': {'size': (stage / 'patch.srd').stat().st_size, 'sha256': sha(stage / 'patch.srd')}}, 'required_members': ['_tkinter.pyd', '_tcl_data/init.tcl', '_tk_data/tk.tcl'], 'app_entry': 'patcher_app', 'required_strings': [public['payload_sha256'], "Solomon's Ring ～地之章～ 简体中文补丁 v1.0.0"], 'forbidden_strings': []}
    embedded = helper('verify_pyinstaller_payloads').verify(exe, embedded_manifest)
    write_report('patcher-embedded-verification.json', embedded)
    public['installer_sha256'] = sha(exe)
    public['installer_gui_checked'] = True
    public['verification_reports'] = ['native-cpu-verification.json', 'native-ccc-verification.json', 'native-layout-verification.json', 'independent-resource-verification.json']
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copy2(REPORT / '字体预览/最终字库回读.png', stage / '最终字库回读.png')
    summaries = {'runtime_tested': False, 'full_human_proofread': False, 'font_approved': 'B Medium 500', 'native_cpu': json.loads((REPORT / 'native-cpu-verification.json').read_text(encoding='utf-8')), 'native_ccc': json.loads((REPORT / 'native-ccc-verification.json').read_text(encoding='utf-8')), 'resources': json.loads((REPORT / 'independent-resource-verification.json').read_text(encoding='utf-8')), 'layout': {k: v for k, v in json.loads((REPORT / 'native-layout-verification.json').read_text(encoding='utf-8')).items() if k != 'shared_metrics'}, 'patcher_gui': gui}
    (stage / '验证摘要.json').write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding='utf-8')
    checksums = '\n'.join((f'{sha(p)}  {p.name}' for p in sorted(stage.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt')) + '\n'
    (stage / 'SHA256SUMS.txt').write_text(checksums, encoding='utf-8')
    DELIVERY.mkdir(exist_ok=True, parents=True)
    final_zip = DELIVERY / 'Solomon_Ring_Earth_PSP_v1.0.0_简体中文补丁_20261206.zip'
    assert not final_zip.exists(), 'Never overwrite a versioned delivery'
    with zipfile.ZipFile(final_zip, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for path in sorted(stage.iterdir()):
            assert path.is_file()
            package.write(path, path.name)
    zip_check = helper('verify_release_bundle_zip').verify_bundle(final_zip, stage)
    write_report('final-zip-verification.json', zip_check)
    extracted = WORK / 'build/packaged_readback'
    extracted.mkdir(exist_ok=False)
    with zipfile.ZipFile(final_zip) as package:
        package.extractall(extracted)
    sums = (extracted / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    for line in sums:
        value, name = line.split('  ', 1)
        assert sha(extracted / name) == value
    assert len(sums) == len(list(extracted.iterdir())) - 1
    packaged_embedded = helper('verify_pyinstaller_payloads').verify(extracted / exe.name, embedded_manifest)
    write_report('final-packaged-exe-verification.json', packaged_embedded)
    progress(_ptp_config.value('text_data_8133bcd285'))
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    before_hash = sha(source)
    assert before_hash == public['source_sha256']
    output = WORK / 'build/packaged_readback/Solomon_Ring_Earth_SC_v1.0.0_verification.iso'
    subprocess.run([str(extracted / exe.name), '--apply', str(source), str(output), '--report', str(REPORT / 'packaged-installer-application.json')], check=True, timeout=120)
    assert sha(output) == public['output_sha256']
    fixed_manifest = json.loads((REPORT / 'fixed-layout-manifest.json').read_text(encoding='utf-8'))
    fixed = helper('verify_fixed_layout').verify(source, output, fixed_manifest)
    write_report('final-fixed-layout-verification.json', fixed)
    original_dir, patched_dir = (iso_directory(source), iso_directory(output))
    assert original_dir == patched_dir
    assert original_dir == sorted([{k: r[k] for k in ('path', 'lba', 'bytes')} for r in intake['iso_members']], key=lambda r: r['path'])
    write_report('final-iso-directory-verification.json', {'all_file_locations_and_sizes_identical': True, 'members': patched_dir, 'runtime_tested': False})
    subprocess.run([_ptp_config.value('input_0b98c81d6a'), '-X', 'utf8', str(WORK / 'verify_resources.py'), '--iso', str(output), '--report', 'final-iso-resources-verification.json'], check=True, timeout=90)
    assert sha(source) == before_hash
    result = {'status': 'STATIC_PASS_RUNTIME_NOT_TESTED', 'version': '1.0.0', 'disc_id': 'ULJM06204', 'zip': str(final_zip), 'bytes': final_zip.stat().st_size, 'sha256': sha(final_zip), 'installer_sha256': sha(exe), 'source_sha256': before_hash, 'output_iso_sha256': sha(output), 'output_iso': str(output), 'runtime_tested': False, 'full_human_proofread': False, 'original_source_preserved': True, 'font_preview_approval': 'User approved B / Source Han Sans SC Medium 500', 'final_zip_member_count': zip_check['member_count'], 'packaged_exe_applied': True, 'fixed_layout_untouched_bytes': fixed['untouched_bytes_compared'], 'source_iso_directory_exact': True, 'images_excluded': True, 'temporary_artifacts_retained': True, 'extra_packaging_artifacts': [_ptp_config.value('input_b0066c5d83'), _ptp_config.value('input_b9562f7f24')]}
    write_report('最终交付.json', result)
    (DELIVERY / (final_zip.name + '.sha256')).write_text(f"{result['sha256']}  {final_zip.name}\n", encoding='utf-8')
    state = json.loads((REPORT / '当前状态.json').read_text(encoding='utf-8'))
    state.update(stage='delivered_static_verified_awaiting_user_runtime', patch_produced=True, final_release=result, runtime_tested=False, next=['User runtime verification of startup, menus, dynamic name, routes and save dialogs; no game/emulator launched by assistant.'], time=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'))
    state['cautions'] = ['Donor declares unproofread machine translation; scenario has not had complete human proofreading.', 'Image-contained text excluded as requested; native keyboard character pages retained.', 'Static/isolated CPU verification does not establish PSP or emulator runtime success.', 'No cleanup authorized for this task; originals, intermediates and release preserved.']
    (REPORT / '当前状态.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    resource_report = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    resource_report['packaging'] = 'Original-tag encrypted PSP EBOOT independently decrypted exactly; final COPY/XOR delta packaged and applied from delivered ZIP.'
    (REPORT / 'resource-build.json').write_text(json.dumps(resource_report, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"已交付v1.0.0：{final_zip}；{result['bytes']}字节，SHA256 {result['sha256']}。最终包EXE实际应用成功，原ISO保持，外部{fixed['untouched_bytes_compared']}字节逐字节一致、ISO全部目录/LBA/长度一致，资源回读通过。runtime_tested=false，等待用户游玩验收；不清理。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
