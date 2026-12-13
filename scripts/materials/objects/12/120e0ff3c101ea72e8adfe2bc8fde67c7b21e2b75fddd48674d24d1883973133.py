"""Verify the sealed release's actual EXE and resources; record pending user test."""
from __future__ import annotations
import _ptp_source_config_54f3a0874c as _ptp_config
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile
from hyakki_intake import WORK, REPORT, ORIGINAL_ISO, load_cpk, progress, save_json, sha256
import hyakki_font_preview as codec
from hyakki_package_v0_1_2 import ARCHIVE, EXE_NAME, PROJECT, PREVIEW, STAGE, SKILL, digest_file, load, module
from hyakki_iso_validation_helpers import assert_inventory, independent_outside_check, independent_key
import pycdlib
ROOT = WORK / 'sealed_zip_validation_v0_1_2'
EVIDENCE = REPORT / '补丁器验证_v0.1.2'

def main():
    candidate = load(REPORT / 'final_delivery_candidate_v0.1.2.json')
    assert candidate['sha256'] == digest_file(ARCHIVE)
    ROOT.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) == 25
        checksums = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        assert len(checksums) == len(names) - 1
        for line in checksums:
            expected, name = line.split('  ', 1)
            assert name in names and sha256(archive.read(name)) == expected
        exe = ROOT / EXE_NAME
        if exe.exists():
            assert exe.read_bytes() == archive.read(EXE_NAME)
        else:
            exe.write_bytes(archive.read(EXE_NAME))
        assert digest_file(exe) == candidate['exe_sha256']
        source_bytes = archive.read('补丁器复现源码.zip')
        with zipfile.ZipFile(io.BytesIO(source_bytes)) as sources:
            assert sources.testzip() is None
            for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip', 'pyinstaller_check_manifest.json', 'build_provenance.json'):
                assert sources.read(name) == (PROJECT / name).read_bytes(), name
    payload_verifier = module('hyakki_sealed_payload_v012', SKILL / 'scripts/verify_pyinstaller_payloads.py')
    embedded = payload_verifier.verify(exe, load(PROJECT / 'pyinstaller_check_manifest.json'))
    save_json(EVIDENCE / 'sealed_zip_embedded_payloads.json', embedded)
    self_report = EVIDENCE / 'sealed_zip_self_check.json'
    if not self_report.exists():
        subprocess.run([str(exe), '--self-check', '--result-json', str(self_report)], check=True, timeout=90)
    assert load(self_report)['status'] == 'PASS_EMBEDDED_PAYLOAD'
    output = ROOT / 'sealed_exe_generated.iso'
    apply_report = EVIDENCE / 'sealed_zip_apply.json'
    if output.exists():
        assert apply_report.exists() and load(apply_report)['sha256'] == digest_file(output)
    else:
        subprocess.run([str(exe), '--apply', str(ORIGINAL_ISO), str(output), '--result-json', str(apply_report)], check=True, timeout=900)
    assert load(apply_report)['status'] == 'PASS'
    manifest = load(PROJECT / 'manifest.json')
    target = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
    independent_views = assert_inventory(output, target)
    outside = independent_outside_check(ORIGINAL_ISO, output, {'changed_files': [r for r in manifest['files'] if 'operations' in r]})
    image = pycdlib.PyCdlib()
    image.open(str(output))
    extracted_cpk = ROOT / 'DATA0.from_sealed_exe.native_readback.cpk'
    cpk_proof = load(REPORT / 'cpk_rebuild_proof_v0.1.2.json')
    actual_paths = [directory.rstrip('/') + '/' + name for directory, _, names in image.walk(iso_path='/') for name in names if independent_key(directory.rstrip('/') + '/' + name) == '/PSP_GAME/USRDIR/DATA/DATA0.CPK']
    assert len(actual_paths) == 1, actual_paths
    if extracted_cpk.exists():
        assert digest_file(extracted_cpk) == cpk_proof['target_sha256']
    else:
        with extracted_cpk.open('xb') as stream:
            image.get_file_from_iso_fp(stream, iso_path=actual_paths[0])
    image.close()
    assert digest_file(extracted_cpk) == cpk_proof['target_sha256']
    helper = load_cpk()
    final = helper.CPK(str(extracted_cpk))
    baseline_path = WORK / 'build/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
    assert digest_file(baseline_path) == cpk_proof['source_sha256']
    baseline = helper.CPK(str(baseline_path))
    assert len(final.entries) == len(baseline.entries) == 5077
    font_proof = load(WORK / 'build_v0_1_2/chillround_font_build_proof.json')
    font_map = {r['member_id']: r for r in font_proof['fonts']}
    original_bytes, final_bytes = (baseline_path.read_bytes(), extracted_cpk.read_bytes())
    checked_fonts, unchanged = ([], 0)
    for old, new in zip(baseline.entries, final.entries):
        assert (old['id'], old['name']) == (new['id'], new['name'])
        if new['id'] not in font_map:
            assert old == new
            at, size = (old['offset'], old['FileSize'])
            assert original_bytes[at:at + size] == final_bytes[at:at + size]
            unchanged += 1
            continue
        proof = font_map[new['id']]
        raw = final.raw(new)
        assert sha256(raw) == proof['target_sha256']
        parsed = codec.read_fnt(raw)
        approved = codec.read_fnt((PREVIEW / 'native_fnt_samples' / proof['name']).read_bytes())
        for cp, glyph in approved['glyphs'].items():
            actual = parsed['glyphs'][cp]
            assert actual['record'][:7] == glyph['record'][:7] and actual['payload'] == glyph['payload']
        assert len(parsed['glyphs']) == proof['glyphs']
        checked_fonts.append({'id': new['id'], 'name': new['name'], 'raw_sha256': sha256(raw), 'approved_sample_exact': True})
    final.f.close()
    baseline.f.close()
    assert len(checked_fonts) == 18 and unchanged == 5059
    assert digest_file(ORIGINAL_ISO) == load(REPORT / 'iso_inventory.json')['iso_sha256'].lower()
    sealed = {'status': 'PASS', 'archive_sha256': digest_file(ARCHIVE), 'exe_sha256': digest_file(exe), 'zip_crc_member_checksums_and_source_payload_exact': True, 'independent_iso_views': independent_views, 'all_target_files_checked': 49, 'outside_write_ranges': outside, 'fonts_read_from_sealed_exe_output': checked_fonts, 'all_non_font_cpk_members_preserved': unchanged, 'original_iso_unchanged': True, 'runtime_tested': False, 'game_or_emulator_launched': False}
    save_json(EVIDENCE / 'sealed_zip_final_resource_check.json', sealed)
    result = dict(candidate)
    result['sealed_zip_recheck_pending'] = False
    result['sealed_zip_status'] = 'PASS'
    result['delivery_status'] = 'delivered_pending_user_runtime_test'
    result['report'] = str(REPORT / '交付报告_v0.1.2_20261209.md')
    save_json(REPORT / 'final_delivery_v0.1.2.json', result)
    timestamp = datetime.now().astimezone().isoformat(timespec='seconds')
    state = load(REPORT / '当前阶段.json')
    state.update({'updated': timestamp, 'stage': 'delivered_chillround_v0.1.2_pending_user_runtime_test', 'version': '0.1.2', 'patch_produced': True, 'runtime_tested': False, 'game_or_emulator_launched': False, 'release': str(ARCHIVE), 'release_sha256': result['sha256'], 'exe': result['exe'], 'missing_required_after_native_fallback': [], 'sealed_zip_validation': 'PASS', 'known_issue_status': 'Await user retest of previously abnormal dialogue glyphs; root cause not established.'})
    save_json(REPORT / '当前阶段.json', state)
    issue_path = REPORT / '字库显示异常与修订台账_v0.1.2.json'
    issue = load(issue_path)
    issue.update({'updated': timestamp, 'approval_received': True, 'patch_produced': True, 'revision': '0.1.2', 'status': 'new_font_patch_delivered_pending_user_runtime_retest', 'release': str(ARCHIVE), 'release_sha256': result['sha256'], 'all_18_fonts_rebuilt': True, 'current_translated_program_native_cpu_lookup_and_raster': 'PASS', 'sealed_zip_and_generated_iso': 'PASS', 'runtime_tested': False, 'missing_required_after_native_fallback': []})
    screenshot = Path(issue['evidence']['screenshot'])
    if screenshot.is_file():
        durable = REPORT / '用户反馈_v0.1.1字形异常.png'
        data = screenshot.read_bytes()
        assert sha256(data) == issue['evidence']['sha256']
        if durable.exists():
            assert durable.read_bytes() == data
        else:
            durable.write_bytes(data)
        issue['evidence']['durable_screenshot'] = str(durable)
    save_json(issue_path, issue)
    native = load(REPORT / 'native_font_cpu_proof_v0.1.2.json')
    lookups = sum((row['all_native_glyph_lookups'] for row in native['fonts']))
    raster_cases = sum((row['native_raster_glyphs_checked'] for row in native['fonts']))
    documentation = f"{_ptp_config.value('text_data_7fcdd32cc3')}{ARCHIVE}`\n\n大小：{result['size']:,} 字节。SHA-256：`{result['sha256']}`。\n\n独立补丁器：`{result['exe']}`。SHA-256：`{result['exe_sha256']}{_ptp_config.value('text_data_2680f0fa9a')}{lookups:,} 次字形查找及字步；批准预览与正式字库的记录和栅格一致。\n- {raster_cases:,}{_ptp_config.value('text_data_cc50cd6d22')}"
    (REPORT / '交付报告_v0.1.2_20261209.md').write_text(documentation, 'utf-8')
    progress(f"v0.1.2已交付：18份寒蝉全圆FNT、5种ISO布局/8类拒绝及封包EXE生成回读通过；ZIP SHA256 {result['sha256']}。runtime_tested:false，等待用户复测原字形异常，旧版本保留。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
