"""Seal and independently read back the memory/layout repair release."""
from __future__ import annotations
import _ptp_source_config_cef921c101 as _ptp_config
import argparse
from datetime import datetime
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import zipfile
from hyakki_intake import WORK, REPORT, ORIGINAL_ISO, save_json, progress, load_cpk, sha256
from hyakki_iso_validation_helpers import assert_inventory, independent_outside_check, independent_key
import pycdlib
ROOT = WORK / 'build_v0_1_3'
PROJECT = WORK / 'patcher_v0_1_3_growth'
STAGE = WORK / 'release_v0_1_3'
CHECK = WORK / 'sealed_zip_validation_v0_1_3'
EVIDENCE = REPORT / '补丁器验证_v0.1.3'
DELIVERY = Path(_ptp_config.value('input_66061b16bd'))
SKILL = Path(_ptp_config.value('input_9b80a97780'))
EXE_NAME = '百鬼夜行_简体中文补丁_v0.1.3.exe'
ARCHIVE = DELIVERY / '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.3_20261210.zip'
BASELINE = DELIVERY / '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.2_20261209.zip'

def load(path):
    return json.loads(Path(path).read_text('utf-8'))

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def package():
    assert not STAGE.exists() and (not ARCHIVE.exists()) and (not (DELIVERY / EXE_NAME).exists())
    assert digest(BASELINE) == '1ded59a30aefb0f7078c53880f47476b8602110ccc594453ddbbeab62dcc13d6'
    capacity = load(ROOT / 'font_capacity_proof_v0.1.3.json')
    layout = load(ROOT / 'layout_proof_v0.1.3.json')
    scripts = load(ROOT / 'rebuilt_scripts_v0.1.3.json')
    cpk = load(ROOT / 'cpk_rebuild_proof_v0.1.3.json')
    pgd = load(ROOT / 'pgd_rebuild_proof_v0.1.3.json')
    toc = load(ROOT / 'native_cpk_cpu_proof_v0.1.3.json')
    compatibility = load(EVIDENCE / 'actual_exe_compatibility.json')
    assert all((x['status'] == 'PASS' for x in (capacity, layout, scripts, cpk, pgd, toc, compatibility)))
    exe = PROJECT / 'dist' / EXE_NAME
    assert digest(exe) == compatibility['exe_sha256']
    assert len(compatibility['layouts']) == 5 and len(compatibility['refusals']) == 8
    embedded = module('hyakki_payload_v013', SKILL / 'scripts/verify_pyinstaller_payloads.py').verify(exe, load(PROJECT / 'pyinstaller_check_manifest.json'))
    save_json(EVIDENCE / 'exe_embedded_payloads.json', embedded)
    manifest = load(PROJECT / 'manifest.json')
    assert manifest['version'] == '0.1.3' and len(manifest['files']) == 49
    STAGE.mkdir()
    (STAGE / EXE_NAME).write_bytes(exe.read_bytes())
    inherited_names = []
    with zipfile.ZipFile(BASELINE) as baseline:
        assert baseline.testzip() is None
        for name in baseline.namelist():
            if name.startswith('LICENSE-') or name in ('译库原始说明.txt', '译库原始许可证.txt', '剧情选项图片翻译清单.json', '字体来源与授权.json', '字体批准记录.json', '01_寒蝉全圆_21px正文十字预览.png', '02_全18套字库字号变体十字预览.png', '字库重建与覆盖校验.json', '原生字库CPU校验.json'):
                (STAGE / name).write_bytes(baseline.read(name))
                inherited_names.append(name)
    for name, proof in (('字库缓冲容量修复与原生加载校验.json', capacity), ('旁白窗口与软换行校验.json', {k: v for k, v in layout.items() if k != 'pages'}), ('安装缓存认证校验.json', pgd), ('原生CPK索引校验.json', toc)):
        save_json(STAGE / name, proof)
    save_json(STAGE / '原版内部文件清单.json', {'disc_id': 'ULJM06184', 'identity_rule': manifest['identity_rule'], 'files': [{'path': r['path'], 'size': r['source_size'], 'sha256': r['source_sha256']} for r in manifest['files']]})
    save_json(STAGE / '目标内部文件清单.json', {'disc_id': 'ULJM06184', 'version': '0.1.3', 'files': [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]})
    save_json(STAGE / '制作来源与范围.json', {'game': '百鬼夜行 ～怪談ロマンス～', 'disc_id': 'ULJM06184', 'platform': 'PSP', 'version': '0.1.3', 'baseline_archive_sha256': digest(BASELINE), 'changes': ['EBOOT: expand five of six fixed FNT buffers to aligned maximum approved font sizes (+330528 bytes total).', 'Correct togaki window profile from assumed 356/0 to actual 328/28; change soft breaks on 626 pages and update associated AKB string-pool counts.'], 'native_root_cause': '0x3D6A0 uses fixed capacities at 0x150FA8; sequential loading overwrites font tails when enlarged fonts exceed those allocations. Old negative control reproduces 食 bitmap corruption; fixed allocations preserve all 18 fonts at both tested relocation bases.', 'wording_and_scope': 'All flat wording, dynamic names, controls, branches and click/page identities preserved. No additional translation or image work.', 'fonts': 'All 18 FNT resources and every other image retain exact v0.1.2 packed bytes/offsets; approved ChillRoundF metrics/rasters unchanged.', 'inherited_materials': inherited_names, 'inherited_validation': 'v0.1.2 glyph raster/coverage/approval evidence is retained with its original version; unchanged font bytes rechecked after corrected native sequential loading.', 'translation_source': 'Supplied Deepseek-V3-250324 unproofread machine translation, plus recorded direct supplements; not full human proofreading.', 'excluded_scope_inherited': ['settings and system prompts excluded by prior user scope', 'other unrequested image text'], 'runtime_tested': False, 'game_or_emulator_launched': False, 'user_runtime_acceptance': 'pending; previous v0.1.2 rendering acceptance failed'})
    documentation = _ptp_config.value('text_data_f997673915')
    (STAGE / '使用说明.txt').write_text(documentation, 'utf-8-sig')
    with zipfile.ZipFile(STAGE / '补丁器复现源码.zip', 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip', 'pyinstaller_check_manifest.json', 'build_provenance.json'):
            bundle.write(PROJECT / name, name)
        bundle.writestr('requirements.txt', 'pyinstaller==6.22.3\n')
        bundle.writestr('复现说明.txt', 'Windows x64、Python 3.13（含Tk/Tcl）、PyInstaller 6.22.3。运行 python build_windows.py --name 百鬼夜行_简体中文补丁_v0.1.3。\n')
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{digest(p)}  {p.name}\n' for p in sorted(STAGE.iterdir()) if p.name != 'SHA256SUMS.txt')), 'utf-8')
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for p in sorted(STAGE.iterdir()):
            archive.write(p, p.name)
    verifier = module('hyakki_bundle_v013', SKILL / 'scripts/verify_release_bundle_zip.py')
    proof = verifier.verify_bundle(ARCHIVE, STAGE)
    save_json(REPORT / 'final_zip_member_proof_v0.1.3.json', proof)
    candidate = {'archive': str(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'sha256': digest(ARCHIVE), 'exe_sha256': digest(exe), 'runtime_tested': False, 'sealed_zip_recheck_pending': True}
    save_json(REPORT / 'final_delivery_candidate_v0.1.3.json', candidate)
    progress('v0.1.3补丁包CRC/全成员哈希通过，开始使用包内EXE重新生成隔离ISO并回读最终CPK/EBOOT。')

def closeout():
    candidate = load(REPORT / 'final_delivery_candidate_v0.1.3.json')
    assert digest(ARCHIVE) == candidate['sha256']
    CHECK.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) and all(('/' not in n and '\\' not in n for n in names))
        sums = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        assert len(sums) == len(names) - 1
        for line in sums:
            value, name = line.split('  ', 1)
            assert sha256(archive.read(name)) == value
        exe = CHECK / EXE_NAME
        if exe.exists():
            assert exe.read_bytes() == archive.read(EXE_NAME)
        else:
            exe.write_bytes(archive.read(EXE_NAME))
        assert digest(exe) == candidate['exe_sha256']
        with zipfile.ZipFile(io.BytesIO(archive.read('补丁器复现源码.zip'))) as sources:
            assert sources.testzip() is None
            for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip'):
                assert sources.read(name) == (PROJECT / name).read_bytes()
    embedded = module('hyakki_sealed_payload_v013', SKILL / 'scripts/verify_pyinstaller_payloads.py').verify(exe, load(PROJECT / 'pyinstaller_check_manifest.json'))
    save_json(EVIDENCE / 'sealed_embedded_payloads.json', embedded)
    self_report = EVIDENCE / 'sealed_self_check.json'
    if not self_report.exists():
        subprocess.run([str(exe), '--self-check', '--result-json', str(self_report)], check=True, timeout=90)
    assert load(self_report)['status'] == 'PASS_EMBEDDED_PAYLOAD'
    output = CHECK / 'sealed_exe_generated.iso'
    apply_report = EVIDENCE / 'sealed_apply.json'
    if output.exists():
        assert digest(output) == load(apply_report)['sha256']
    else:
        subprocess.run([str(exe), '--apply', str(ORIGINAL_ISO), str(output), '--result-json', str(apply_report)], check=True, timeout=900)
    assert load(apply_report)['status'] == 'PASS'
    manifest = load(PROJECT / 'manifest.json')
    views = assert_inventory(output, [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']])
    outside = independent_outside_check(ORIGINAL_ISO, output, {'changed_files': [r for r in manifest['files'] if 'operations' in r]})
    image = pycdlib.PyCdlib()
    image.open(str(output))
    extracted = {}
    for directory, _, names in image.walk(iso_path='/'):
        for name in names:
            path = directory.rstrip('/') + '/' + name
            canonical = independent_key(path)
            if canonical not in {'/PSP_GAME/USRDIR/DATA/DATA0.CPK', '/PSP_GAME/SYSDIR/EBOOT.BIN'}:
                continue
            dest = CHECK / ('sealed_DATA0.cpk' if canonical.endswith('.CPK') else 'sealed_EBOOT.BIN')
            if not dest.exists():
                with dest.open('xb') as stream:
                    image.get_file_from_iso_fp(stream, iso_path=path)
            expected = next((r for r in manifest['files'] if r['path'] == canonical))
            assert digest(dest) == expected['target_sha256']
            extracted[canonical] = dest
    image.close()
    helper = load_cpk()
    cpk = helper.CPK(str(extracted['/PSP_GAME/USRDIR/DATA/DATA0.CPK']))
    baseline = helper.CPK(str(WORK / 'build_v0_1_2/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'))
    scripts = {r['id']: r for r in load(ROOT / 'rebuilt_scripts_v0.1.3.json')['members']}
    changed_count, untouched_count = (0, 0)
    for old, new in zip(baseline.entries, cpk.entries):
        assert (old['id'], old['name']) == (new['id'], new['name'])
        if new['id'] in scripts:
            assert sha256(cpk.raw(new)) == scripts[new['id']]['target_sha256']
            changed_count += 1
        else:
            assert old == new
            baseline.f.seek(old['offset'])
            cpk.f.seek(new['offset'])
            assert baseline.f.read(old['FileSize']) == cpk.f.read(new['FileSize'])
            untouched_count += 1
    cpk.f.close()
    baseline.f.close()
    decoded = CHECK / 'sealed_EBOOT.readback.elf'
    if not decoded.exists():
        subprocess.run([_ptp_config.value('input_64c4679014'), '-o', str(decoded), str(extracted['/PSP_GAME/SYSDIR/EBOOT.BIN'])], capture_output=True, check=True)
    assert decoded.read_bytes() == (ROOT / 'translated_EBOOT.v0.1.3.elf').read_bytes()
    sealed = {'status': 'PASS', 'archive_sha256': digest(ARCHIVE), 'exe_sha256': digest(exe), 'generated_iso_sha256': digest(output), 'independent_views': views, 'outside_check': outside, 'cpk_changed_members_exact': changed_count, 'cpk_untouched_members_exact': untouched_count, 'all_18_approved_fonts_exact': True, 'sealed_eboot_independent_decryption_exact': True, 'runtime_tested': False, 'game_or_emulator_launched': False}
    save_json(EVIDENCE / 'sealed_zip_readback.json', sealed)
    delivered_exe = DELIVERY / EXE_NAME
    if delivered_exe.exists():
        assert digest(delivered_exe) == digest(exe)
    else:
        delivered_exe.write_bytes(exe.read_bytes())
    ARCHIVE.with_suffix('.zip.sha256').write_text(f'{digest(ARCHIVE)}  {ARCHIVE.name}\n', 'utf-8')
    result = {**candidate, 'exe': str(delivered_exe), 'sealed_zip_recheck_pending': False, 'sealed_zip_status': 'PASS', 'delivery_status': 'delivered_pending_user_runtime_test'}
    save_json(REPORT / 'final_delivery_v0.1.3.json', result)
    capacity = load(ROOT / 'font_capacity_proof_v0.1.3.json')
    layout = load(ROOT / 'layout_proof_v0.1.3.json')
    report = f"# 百鬼夜行 PSP v0.1.3 交付记录\n\n成品：{ARCHIVE}\n大小：{ARCHIVE.stat().st_size} 字节\nSHA-256：{digest(ARCHIVE)}\n补丁器：{delivered_exe}\n补丁器 SHA-256：{digest(exe)}{_ptp_config.value('text_data_a023f675c4')}{capacity['additional_heap_bytes']}{_ptp_config.value('text_data_92e97346e3')}{layout['corrected_soft_break_pages']}{_ptp_config.value('text_data_7e39a33617')}{changed_count}个修改成员精确，\n{untouched_count}{_ptp_config.value('text_data_e161e34385')}"
    report_path = REPORT / '交付报告_v0.1.3_20261210.md'
    report_path.write_text(report, 'utf-8')
    state_path = REPORT / '当前阶段.json'
    state = load(state_path)
    state.update({'updated': datetime.now().astimezone().isoformat(timespec='seconds'), 'version': '0.1.3', 'stage': 'delivered_v0.1.3_memory_and_togaki_repair_pending_user_test', 'release': str(ARCHIVE), 'release_sha256': digest(ARCHIVE), 'exe': str(delivered_exe), 'runtime_tested': False, 'runtime_acceptance': 'pending_user_test', 'known_issue_status': 'Native memory overwrite and togaki profile repaired with reproducing negative controls; game display still requires user test.', 'report': str(report_path)})
    save_json(state_path, state)
    ledger = load(REPORT / '字库与译文修订台账_v0.1.3.json')
    ledger.update({'status': 'static_repair_delivered_pending_user_runtime_test', 'memory_capacity_proof': str(REPORT / 'font_capacity_proof_v0.1.3.json'), 'layout_proof': str(REPORT / 'layout_proof_v0.1.3.json'), 'flat_wording_unchanged': True, 'release': str(ARCHIVE), 'root_cause_reproduced': "Fixed font buffer overflow; next font overwrites prior font's trailing bitmap data.", 'layout_cause_reproduced': 'togaki maps to window2 328/28, not normal 356/0.'})
    save_json(REPORT / '字库与译文修订台账_v0.1.3.json', ledger)
    progress(f'v0.1.3已交付：字库固定容量与626页旁白软换行修复；封包EXE/最终资源回读通过。ZIP SHA256 {digest(ARCHIVE)}；runtime_tested:false，等待用户复测。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('package', 'closeout'))
    args = parser.parse_args()
    {'package': package, 'closeout': closeout}[args.step]()
