"""Publish the revised compatibility wrapper, preserving all v1.0 payloads."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
W = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(W))
from build_iso_delta import digest
BUILD = W / 'build_v1_1'
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
DELIVERY = Path(_ptp_config.value('input_22d29929d8'))
STEM = 'GarnetCradle_PSP_CHS_N2_v1.1_20261206'

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def main():
    manifest = json.loads((BUILD / 'member_manifest.json').read_text('utf8'))
    tests = json.loads((BUILD / 'member_installer_compatibility_proof.json').read_text('utf8'))
    previous = json.loads((W / 'build/release_verification.json').read_text('utf8'))
    baseline = json.loads((W / 'build/iso_delta_proof.json').read_text('utf8'))
    gui = json.loads((BUILD / 'gui_startup_proof.json').read_text('utf8'))
    exe = BUILD / 'GarnetCradle_PSP_CHS_N2_v1.1.exe'
    assert tests['installer_sha256'] == digest(exe) == gui['installer_sha256']
    assert tests['positive_count'] == 5 and tests['negative_count'] == 5
    assert tests['all_three_target_locations_changed_in_test']
    assert tests['same_target_file_hashes_for_all_layouts']
    assert gui['file_dialog_startup_verified'] and gui['cancel_exit_code'] == 0
    assert not tests['runtime_tested']
    old_payloads = {r['member']: r['sha256'] for r in baseline['changed_members']}
    new_payloads = {r['path']: r['patched_sha256'] for r in manifest['members'] if r['changed']}
    assert old_payloads == new_payloads
    for path in (Path(previous['archive']), Path(previous['delivery_archive'])):
        assert digest(path) == previous['sha256']
    root = OUT / 'release_v1.1_N2'
    root.mkdir(exist_ok=False)
    shutil.copyfile(exe, root / exe.name)
    old_root = OUT / 'release_v1.0_N2'
    for filename in ('字体许可_OFL_1.1.txt', '源流明朝_原作者说明.md', '译库原附许可_CC_BY-NC-ND_4.0.txt'):
        shutil.copyfile(old_root / filename, root / filename)
    save(root / '内部游戏文件清单.json', manifest)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat()
    proof_cases = []
    for row in tests['positive_cases']:
        proof_cases.append({k: row[k] for k in ('case', 'source_bytes', 'source_sha256', 'output_bytes', 'output_sha256', 'source_unchanged', 'required_files', 'all_unowned_input_bytes_identical', 'all_record_timestamps_preserved', 'all_unmodified_file_locations_preserved', 'updated_current_record_locations', 'namespace_count', 'moved_records')})
    audit = dict(version='N2 v1.1', created_at=now, revision='Match internal game files and resolve current ISO locations', game_content_unchanged_from_v1_0=True, previous_patch_sha256=previous['sha256'], changed_payloads_identical=new_payloads, required_internal_files=19, validation_basis='per-file length and SHA-256', whole_image_size_or_hash_locked=False, timestamps_or_file_LBAs_locked=False, tests=dict(actual_release_EXE=exe.name, actual_release_EXE_sha256=digest(exe), successful_layout_cases=proof_cases, rejected_cases=tests['negative_cases'], reordered_game_file_extents=tests['reordered_game_file_extents'], GUI_startup=gui, gameplay_or_emulator_launched=False), retained_content_proofs={name: json.loads((W / 'build' / name).read_text('utf8')) for name in ('final_script_readback.json', 'native_full_font_verification.json', 'crypto_readback_proof.json')}, runtime_tested=False, user_gameplay_acceptance_pending=True)
    save(root / '离线验证报告.json', audit)
    public = dict(patch=STEM, title_id='ULJM05858', app_version='01.00', platform='PSP', created_at=now, patcher=exe.name, patcher_sha256=digest(exe), format='GRCFIL01/GZIP: game-file-relative XOR deltas', compatibility=dict(required_internal_files=19, file_manifest='内部游戏文件清单.json', whole_ISO_size_locked=False, whole_ISO_hash_locked=False, current_file_locations_resolved_at_patch_time=True, primary_and_Joliet_views_updated=True, metadata_and_padding_preserved=True), delta=dict(bytes=manifest['delta_bytes'], sha256=manifest['delta_sha256']), game_content_baseline='N2 v1.0; all three modified game-file hashes unchanged', changed_game_files=new_payloads, font_preview_approval='N2-v7', successful_ISO_layout_cases=tests['positive_count'], rejected_cases=tests['negative_count'], full_game_or_keys_included=False, source_ISO_modified=False, runtime_tested=False)
    save(root / '发布清单.json', public)
    note = _ptp_config.value('text_data_f82625dfad')
    (root / '使用说明.txt').write_text(note.replace('\n', '\r\n'), encoding='utf-8-sig')
    sums = ''.join((f'{digest(p)} *{p.name}\n' for p in sorted(root.iterdir())))
    (root / 'SHA256SUMS.txt').write_text(sums, encoding='utf8')
    archive = OUT / (STEM + '.zip')
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(root.iterdir()):
            z.write(path, path.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == {p.name for p in root.iterdir()}
        for path in root.iterdir():
            assert z.read(path.name) == path.read_bytes()
        for line in z.read('SHA256SUMS.txt').decode('utf8').splitlines():
            sha, name = line.split(' *', 1)
            assert hashlib.sha256(z.read(name)).hexdigest() == sha
        assert hashlib.sha256(z.read(exe.name)).hexdigest() == tests['installer_sha256']
        assert json.loads(z.read('内部游戏文件清单.json')) == manifest
    target = DELIVERY / archive.name
    with archive.open('rb') as src, target.open('xb') as dst:
        shutil.copyfileobj(src, dst)
    fingerprint = digest(archive)
    assert digest(target) == fingerprint
    for directory in (OUT, DELIVERY):
        with (directory / (STEM + '_使用说明.txt')).open('xb') as dst:
            dst.write((root / '使用说明.txt').read_bytes())
        (directory / (STEM + '.sha256.txt')).write_text(f'{fingerprint} *{archive.name}\n', encoding='utf8')
    result = dict(archive=str(archive), delivery_archive=str(target), bytes=archive.stat().st_size, sha256=fingerprint, installer_sha256=digest(exe), ZIP_members=sorted((p.name for p in root.iterdir())), required_internal_files=19, full_ISO_hash_or_size_not_used=True, successful_layout_cases=5, rejected_cases=5, v1_0_game_files_unchanged=True, previous_release_preserved=True, previous_release_sha256=previous['sha256'], ZIP_CRC_and_member_hashes_passed=True, delivery_copy_verified=True, runtime_tested=False, user_acceptance_pending=True, cleanup_performed=False)
    save(BUILD / 'release_verification.json', result)
    save(OUT / (STEM + '_交付核验.json'), result)
    state_file = W / 'project_state.json'
    state = json.loads(state_file.read_text('utf8'))
    history = state.setdefault('release_history', [])
    if not any((r.get('sha256') == previous['sha256'] for r in history)):
        history.append(previous)
    state.update(updated_at=now, phase='released_v1_1_member_matched', release=result, compatibility='internal game-file SHA-256; current ISO file locations', whole_ISO_size_or_hash_locked=False, formal_patch_built=True, runtime_tested=False, user_acceptance_pending=True, cleanup_performed=False)
    state.setdefault('completed', []).append('v1.1 member-based ISO patching: 5 compatible layouts and 5 negative controls passed')
    save(state_file, state)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
