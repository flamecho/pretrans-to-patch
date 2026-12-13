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
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_ff2c8d8e3b'))
SKILL = Path(_ptp_config.value('input_e2ecf97650'))
DELIVERY = Path(_ptp_config.value('input_c8446afca0'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def helper(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def record(name, value):
    (REPORT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_3b48caa6a6'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp} [Solomon 地 PSP] {text}\n')

def main():
    stage = WORK / 'build/v1.0.1/release'
    exe = stage / 'Solomon_Ring_Earth_SC_Patcher.exe'
    public = json.loads((stage / 'release_manifest.json').read_text(encoding='utf-8'))
    gui = json.loads((REPORT / 'patcher-gui-v1.0.1.json').read_text(encoding='utf-8'))
    assert gui['mapped'] and gui['visible_buttons'] == 2
    manifest = {'embedded_payloads': {'patch.srd': {'size': (stage / 'patch.srd').stat().st_size, 'sha256': sha(stage / 'patch.srd')}}, 'required_members': ['_tkinter.pyd', '_tcl_data/init.tcl', '_tk_data/tk.tcl'], 'app_entry': 'patcher_app_v101', 'required_strings': [public['payload_sha256'], "Solomon's Ring ～地之章～ 简体中文补丁", '_简体中文.iso'], 'forbidden_strings': ['支持的原版大小：356,909,056 字节。生成时自动核对完整 SHA-256。', 'Solomon_Ring_Earth_SC_v1.0.0.iso']}
    record('patcher-embedded-v1.0.1.json', helper('verify_pyinstaller_payloads').verify(exe, manifest))
    public['installer_sha256'] = sha(exe)
    public['installer_gui_checked'] = True
    public['baseline_repair'] = 'BGM and25 fullwidth non-descending capitals move down2 atlas pixels; unrelated cells and text unchanged.'
    public['default_output'] = 'same parent / source stem + _简体中文.iso'
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copy2(REPORT / '字体预览/v1.0.1_混排基线修正.png', stage / '混排基线修正.png')
    summary = {'runtime_tested': False, 'gui': gui, 'font_revision': json.loads((REPORT / 'font-revision-v1.0.1.json').read_text(encoding='utf-8')), 'dump_compatibility': json.loads((REPORT / 'dump-compatibility-v1.0.1.json').read_text(encoding='utf-8')), 'resources': json.loads((REPORT / 'independent-resource-verification.json').read_text(encoding='utf-8'))}
    (stage / '验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (stage / '依赖与重建说明.txt').write_text(_ptp_config.value('text_data_2074e5baf7'), encoding='utf-8-sig')
    (stage / 'SHA256SUMS.txt').write_text('\n'.join((f'{sha(p)}  {p.name}' for p in sorted(stage.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.txt')) + '\n', encoding='utf-8')
    final_zip = DELIVERY / 'Solomon_Ring_Earth_PSP_v1.0.1_简体中文补丁_20261206.zip'
    assert not final_zip.exists()
    with zipfile.ZipFile(final_zip, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for path in sorted(stage.iterdir()):
            assert path.is_file()
            package.write(path, path.name)
    checked = helper('verify_release_bundle_zip').verify_bundle(final_zip, stage)
    record('final-zip-v1.0.1.json', checked)
    extracted = WORK / 'build/v1.0.1/packaged_readback'
    extracted.mkdir(exist_ok=False)
    with zipfile.ZipFile(final_zip) as package:
        package.extractall(extracted)
    lines = (extracted / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    for line in lines:
        wanted, name = line.split('  ', 1)
        assert sha(extracted / name) == wanted
    assert len(lines) == len(list(extracted.iterdir())) - 1
    record('packaged-exe-v1.0.1.json', helper('verify_pyinstaller_payloads').verify(extracted / exe.name, manifest))
    progress('v1.0.1最终ZIP已回读，指定提示和旧输出文件名均不在EXE代码常量中，差分/GUI依赖及逐文件校验通过；正在运行最终包EXE核验标准原盘和不同布局样本。')
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    canonical_output = extracted / 'canonical_简体中文.iso'
    subprocess.run([str(extracted / exe.name), '--apply', str(source), str(canonical_output), '--report', str(REPORT / 'packaged-application-v1.0.1.json')], check=True, timeout=120)
    assert sha(canonical_output) == public['canonical_output_sha256']
    source_members = {r['path'].casefold(): r for r in intake['iso_members']}
    regions = [{'id': m['path'], 'offset': source_members[m['path'].casefold()]['lba'] * 2048, 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    fixed = helper('verify_fixed_layout').verify(source, canonical_output, {'source_sha256': public['canonical_source_sha256'], 'regions': regions})
    record('final-fixed-layout-v1.0.1.json', fixed)
    subprocess.run([_ptp_config.value('input_d14c3b79e4'), '-X', 'utf8', str(WORK / 'verify_resources.py'), '--iso', str(canonical_output), '--report', 'final-resources-v1.0.1.json'], check=True, timeout=90)
    variant = extracted / '不同dump布局.iso'
    shutil.copy2(WORK / 'build/v1.0.1/compatibility/相同游戏文件_不同布局.iso', variant)
    subprocess.run([str(extracted / exe.name), '--apply', str(variant), '--report', str(REPORT / 'packaged-variant-application-v1.0.1.json')], check=True, timeout=120)
    variant_result = json.loads((REPORT / 'packaged-variant-application-v1.0.1.json').read_text(encoding='utf-8'))
    assert Path(variant_result['output']).name == '不同dump布局_简体中文.iso'
    locations = variant_result['iso_member_locations']
    variant_ranges = [{'id': m['path'], 'offset': locations[m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in public['patch_members']]
    variant_fixed = helper('verify_fixed_layout').verify(variant, Path(variant_result['output']), {'source_sha256': variant_result['source_sha256'], 'regions': variant_ranges})
    record('packaged-variant-fixed-layout-v1.0.1.json', variant_fixed)
    result = {'version': '1.0.1', 'zip': str(final_zip), 'bytes': final_zip.stat().st_size, 'sha256': sha(final_zip), 'installer_sha256': sha(exe), 'payload_sha256': public['payload_sha256'], 'canonical_output_iso_sha256': sha(canonical_output), 'runtime_tested': False, 'packaged_standard_and_layout_variant_applied': True, 'unchanged_original_iso': True, 'text_and_soft_wraps_frozen': True, 'font_repair_scope': '25 fullwidth capital glyphs; approved Han sample unchanged', 'source_compatibility': 'Exact12 game-file contents; source ISO total size/hash not a gate. Synthetic different-LBA280295424-byte fixture tested in addition to356909056-byte original.', 'known_limits': ['Different game-file content, revisions, missing files and unsupported extents rejected.', 'No claim of testing every real dump tool; alternate-layout test fixture is synthetic.', 'No game/emulator/hardware launched; new in-game typography awaits user feedback.'], 'final_zip_member_count': checked['member_count']}
    record('最终交付_v1.0.1.json', result)
    (DELIVERY / (final_zip.name + '.sha256')).write_text(f"{result['sha256']}  {final_zip.name}\n", encoding='utf-8')
    state = json.loads((REPORT / '当前状态.json').read_text(encoding='utf-8'))
    previous = dict(state['final_release'])
    previous['superseded_reason'] = 'User screenshot identified floating BGM fullwidth capitals; v1.0.0 typography acceptance invalidated. Binary integrity evidence retained.'
    state.setdefault('release_history', []).append(previous)
    state.update(final_release=result, stage='v1.0.1_delivered_baseline_and_dump_compatibility_repaired', runtime_tested=False, final_audit=str(REPORT / '最终交付说明_v1.0.1.md'), time=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), next=['User checks corrected BGM baseline in game; no new font-family approval needed for scoped baseline repair.'])
    (REPORT / '当前状态.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(f"v1.0.1已交付：{final_zip}；SHA256 {result['sha256']}，{result['bytes']}字节。最终包EXE在标准原盘和重排小体积ISO两例均成功；默认_简体中文命名及范围外逐字节保持通过。游戏运行效果待用户确认，不清理旧版。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
