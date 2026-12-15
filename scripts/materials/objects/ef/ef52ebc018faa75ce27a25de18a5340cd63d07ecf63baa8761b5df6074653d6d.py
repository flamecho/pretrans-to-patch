"""Independently read back recycle receipts and publish durable recovery pointers."""
import _ptp_source_config_50b437fb59 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
CLOSEOUT = ROOT / 'reports/closeout_2026-12-05_v0.3.10'
SKILL = Path(_ptp_config.value('input_3311e3e25f'))
CASE = SKILL / 'project-cases/sins-of-kaleido-ns-20261205/revision-v0.3.10'
PROGRESS = Path(_ptp_config.value('input_b78acaa485'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_text('utf-8-sig'))

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert not (CLOSEOUT / 'final-verification.json').exists(), 'Read the existing result instead of rerunning a completed closeout.'
    receipt = read(CLOSEOUT / 'recycle-receipts.json')
    assert receipt['status'] == 'RECYCLED_AND_VERIFIED'
    assert receipt['no_permanent_delete'] and receipt['preexisting_bin_payloads_preserved'] and (not receipt['quota_changed'])
    assert receipt['target_count'] == 4 and receipt['files'] == 185 and (receipt['bytes'] == 2487824364)
    for item in receipt['items']:
        original, payload = (Path(item['original_path']), Path(item['payload']))
        assert not original.exists() and payload.exists()
        assert item['source_absent'] and item['payload_inventory_matches'] and item['transfer_flags'] & 128
        raw = Path(item['metadata']).read_bytes()
        version = int.from_bytes(raw[:8], 'little')
        assert version in (1, 2)
        offset = 28 if version == 2 else 24
        assert raw[offset:].decode('utf-16-le').split('\x00')[0].casefold() == str(original).casefold()
    protected = read(CLOSEOUT / 'protected_delivery_inventory.json')['files']
    for item in protected:
        path = Path(item['path'])
        assert path.is_file() and path.stat().st_size == item['bytes'] and (sha(path) == item['sha256']), path
    gate = read(CLOSEOUT / 'archive-ready-for-recycle.json')
    for item in gate['files']:
        assert sha(item['path']) == item['sha256'], item['path']
    assert sha(ROOT / 'reports/extraction_reaudit/main') == '996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477'
    assert sha(ROOT / 'source_unpack/source_assets/Data/Managed/Metadata/global-metadata.dat') == 'cd18fb031ca017bbc5764daf1d88f38cc42ff595ea22c7b055b86a487888ece0'
    historical = CLOSEOUT / 'historical-native-voice-records.zip'
    manifest = read(CLOSEOUT / 'historical-native-voice-manifest.json')
    assert sha(historical) == manifest['sha256']
    accepted_evidence = []
    direct_names = {'final_zip_voice_cpu_probe.json', 'final_zip_resource_readback.json', 'nameplate_small_revision.json', 'voice_native_build.json', 'voice_route_plan_summary.json', 'literal_initialization_cpu_probe.json'}
    with zipfile.ZipFile(historical) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {item['path'] for item in manifest['files']}
        for item in manifest['files']:
            data = archive.read(item['path'])
            assert len(data) == item['bytes'] and digest(data) == item['sha256']
            original_path = ROOT / item['path']
            owner = next((row for row in receipt['items'] if original_path.is_relative_to(Path(row['original_path']))))
            recycled = Path(owner['payload']) / original_path.relative_to(Path(owner['original_path']))
            assert sha(recycled) == item['sha256']
            if Path(item['path']).name in direct_names:
                target = CLOSEOUT / 'accepted-evidence' / Path(item['path']).name
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as stream:
                    stream.write(data)
                accepted_evidence.append({'path': str(target), 'archived_member': item['path'], 'sha256': sha(target)})
    for directory in [CASE, CASE.parent]:
        old_manifest = read(directory / 'archive-manifest.json')
        for item in old_manifest['files']:
            assert sha(directory / item['path']) == item['sha256']
    accepted = read(CLOSEOUT / 'user_acceptance.json')
    recovery = {'status': 'ACCEPTED_AND_CLOSED', 'user_accepted': True, 'agent_runtime_tested': False, 'packages': accepted['packages'], 'direct_accepted_evidence': accepted_evidence, 'full_historical_records': {'path': str(historical), 'sha256': sha(historical), 'files': len(manifest['files'])}, 'skill_archive': str(CASE), 'recycle_receipts': str(CLOSEOUT / 'recycle-receipts.json'), 'historical_paths_are_diagnostic_only': True, 'resuming': 'For a new authorized repair, extract retained delivery ZIPs into a NEW isolated work directory. Historical plans are inside the records ZIP; all project source scripts, source_unpack and .venv remain. Do not restore source files over an accepted patch or recreate an absent Eden installation.'}
    dump(CLOSEOUT / 'current-recovery-index.json', recovery)
    defects = read(ROOT / 'reports/缺陷修复台账_2026-12-05_v0.3.10.json')
    for issue in defects['issues']:
        issue['user_acceptance'] = 'USER_ACCEPTED_V0.3.10_2026-12-05'
    defects.update({'user_accepted': True, 'agent_runtime_tested': False, 'runtime_test_details_supplied': False, 'evidence': str(CLOSEOUT / 'current-recovery-index.json'), 'historical_build_report_unchanged': True})
    dump(ROOT / 'reports/缺陷修复台账_2026-12-05_v0.3.10_验收.json', defects)
    report = f"{_ptp_config.value('text_data_3098716e8f')}"
    for item in accepted['packages']:
        report += f"- `{item['path']}`\n  字节：{item['bytes']}；SHA-256：`{item['sha256']}`。\n"
    report += f"{_ptp_config.value('text_data_0774699b0f')}{SKILL}{_ptp_config.value('text_data_2596808b75')}{CASE}{_ptp_config.value('text_data_4949a444aa')}{historical}{_ptp_config.value('text_data_0427b3abf6')}"
    for item in receipt['items']:
        report += f"- `{item['original_path']}`：{item['files']}文件，{item['bytes']}字节；原路径已消失，对应回收站载荷和原路径元数据核对一致。\n"
    report += _ptp_config.value('text_data_ab1cf92a83')
    report_path = CLOSEOUT / '结项归档与清理报告.md'
    with report_path.open('x', encoding='utf-8') as stream:
        stream.write(report)
    readme = ROOT.parent / 'README.md'
    old = readme.read_text('utf-8-sig')
    assert '## 当前：v0.3.10 已验收并完成归档' not in old
    title, tail = old.split('\n', 1)
    header = '\n## 当前：v0.3.10 已验收并完成归档（2026-12-05）\n\n'
    header += _ptp_config.value('text_data_177d387299')
    for item in accepted['packages']:
        header += f"- `{item['path']}`；SHA-256 `{item['sha256']}`。\n"
    header += _ptp_config.value('text_data_9f1bfa03fd')
    with readme.open('w', encoding='utf-8') as stream:
        stream.write(title + '\n' + header + tail)
    result = {'status': 'ACCEPTED_ARCHIVED_RECYCLED_AND_VERIFIED', 'user_accepted': True, 'agent_runtime_tested': False, 'protected_delivered_files_unchanged': len(protected), 'original_executable_and_metadata_unchanged': True, 'all_archive_gate_hashes_unchanged': True, 'historical_text_files_checked_against_recycled_payloads': len(manifest['files']), 'recycle_targets': 4, 'recycle_files': 185, 'recycle_bytes': 2487824364, 'no_permanent_delete': True, 'preexisting_bin_payloads_preserved': True, 'quota_changed': False, 'receipt_metadata_and_payloads_independently_verified': True, 'report': str(report_path), 'recovery': str(CLOSEOUT / 'current-recovery-index.json'), 'packages': accepted['packages']}
    dump(CLOSEOUT / 'final-verification.json', result)
    closeout_rows = []
    for filename in ['user_acceptance.json', 'skill-validation.json', 'reference-link-validation.json', 'retention-map.json', 'redundant-stage-verification.json', 'recycle-plan.json', 'recycle-receipts.json', 'current-recovery-index.json', 'final-verification.json', '结项归档与清理报告.md']:
        source, target = (CLOSEOUT / filename, CASE / 'closeout' / filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        assert not target.exists()
        shutil.copy2(source, target)
        assert sha(target) == sha(source)
        closeout_rows.append({'path': filename, 'sha256': sha(target), 'bytes': target.stat().st_size})
    source = Path(__file__)
    target = CASE / 'closeout/finalize_native_voice_closeout_20261205.py'
    shutil.copy2(source, target)
    closeout_rows.append({'path': target.name, 'sha256': sha(target), 'bytes': target.stat().st_size})
    dump(CASE / 'closeout/closeout-index.json', {'status': 'PASS', 'initial_snapshot_manifest_unchanged': True, 'files': closeout_rows})
    for item in closeout_rows:
        assert sha(CASE / 'closeout' / item['path']) == item['sha256']
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with PROGRESS.open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {stamp}{_ptp_config.value('text_data_e0cb76204a')}{report_path}。\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
