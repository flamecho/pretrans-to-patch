"""Complete only the remaining authorized batch after explicit user clarification."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from archive_jewelic import BASE, CASE, FINAL, HERE, NEW, OLD, SKILL, progress, sha, stamp, write_json
from finish_jewelic import inspect_files, receipt_for

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def check_protected():
    rows = read(HERE / 'protected_before.json')
    for row in rows:
        path = Path(row['path'])
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], path
    return len(rows)

def main():
    confirmation = read(HERE / 'user_confirmed_bin_clear.json')
    assert confirmation['user_statement'] == '我清理了'
    assert not OLD.exists() and NEW.exists()
    assert NEW.resolve() == NEW and NEW.parent == BASE
    assert not (HERE / 'recycle_intent_1.json').exists(), 'Read actual receipt state before a partial-operation retry.'
    assert not (HERE / 'recycle_verified_1.json').exists()
    records = read(HERE / 'archive_manifest.json')['records']
    for row in records:
        path = Path(row['destination'])
        assert sha(path) == row['sha256'], path
        if row.get('gzip'):
            with gzip.open(path, 'rb') as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['source_sha256']
    protected_before = check_protected()
    plan = read(HERE / 'recycle_plan.json')
    target = plan['targets'][1]
    assert target['root'] == str(NEW) and target['file_count'] == 702
    assert sha(target['listing']) == target['listing_sha256']
    with gzip.open(target['listing'], 'rt', encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    actual = inspect_files(NEW)
    assert set(actual) == {r['path'] for r in rows}
    link_changes = []
    last = time.monotonic()
    for number, row in enumerate(rows, 1):
        path = actual[row['path']]
        stat = path.stat()
        assert (stat.st_size, stat.st_mtime_ns, stat.st_ino) == (row['bytes'], row['mtime_ns'], row['file_id']), path
        assert sha(path) == row['sha256'], path
        after = path.stat()
        assert (after.st_size, after.st_mtime_ns, after.st_ino) == (stat.st_size, stat.st_mtime_ns, stat.st_ino)
        if stat.st_nlink != row['links']:
            assert row['path'] == 'original/INSTALL.DNS.decrypt' and row['links'] == 2 and (stat.st_nlink == 1)
            link_changes.append({'path': row['path'], 'before': 2, 'now': 1, 'reason': 'Other link was in the first batch the user manually removed; content/ID unchanged.'})
        if time.monotonic() - last > 60:
            progress(f'用户确认后续办：剩余目录回收前重新核验{number}/702文件，成品/403项归档保持；第一批按用户处置不恢复。')
            last = time.monotonic()
    assert sum((len(dirs) for _, dirs, _ in os.walk(NEW))) == target['directory_count']
    helper = HERE / 'recycle_only_native.cs'
    assert sha(helper) == read(HERE / 'archive_gate.json')['native_helper_sha256']
    source = (HERE / 'recycle_jewelic.ps1').read_text('utf-8-sig')
    directory64 = base64.b64encode(str(HERE).encode('utf-16-le')).decode('ascii')
    source = source.replace('$here = $PSScriptRoot', "$here = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('" + directory64 + "'))")
    encoded = base64.b64encode(('& {\n' + source + '\n} -Index 1').encode('utf-16-le')).decode('ascii')
    write_json(HERE / 'remaining_batch_gate.json', {'checked': stamp(), 'all_passed': True, 'archive_records_verified': len(records), 'protected_files_verified': protected_before, 'source_files_full_sha256_verified': len(rows), 'only_target': str(NEW), 'user_confirmed_first_batch_manual_clear': True, 'first_batch_restoration_performed': False, 'known_link_count_changes': link_changes, 'shell_script_sha256': sha(HERE / 'recycle_jewelic.ps1'), 'native_helper_sha256': sha(helper)})
    progress('用户确认手动清理第一批后，剩余702文件完整哈希、403项归档及65份保护文件再核验通过；现在只回收软换行工作目录，立即保存新凭据并核对。')
    log_path = HERE / 'remaining_batch_shell_log.txt'
    assert not log_path.exists()
    result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', encoded], capture_output=True)
    with log_path.open('x', encoding='utf-8') as stream:
        stream.write((result.stdout + result.stderr).decode('utf-8', errors='replace'))
    assert result.returncode == 0, log_path
    assert not NEW.exists()
    preflight = read(HERE / 'recycle_preflight_1.json')
    bin_path = Path(preflight['binPath'])
    receipt = receipt_for(NEW, bin_path)
    write_json(HERE / 'recycle_receipt_observed_1.json', receipt)
    payload = Path(receipt['payload'])
    actual = inspect_files(payload)
    assert set(actual) == {r['path'] for r in rows}
    with (HERE / 'recycle_file_journal_1.jsonl').open('x', encoding='utf-8') as journal:
        for number, row in enumerate(rows, 1):
            path = actual[row['path']]
            stat = path.stat()
            assert (stat.st_size, stat.st_mtime_ns, stat.st_ino) == (row['bytes'], row['mtime_ns'], row['file_id'])
            assert sha(path) == row['sha256'], path
            journal.write(json.dumps({'path': row['path'], 'sha256': row['sha256'], 'file_id': stat.st_ino}, ensure_ascii=False) + '\n')
            journal.flush()
            if time.monotonic() - last > 60:
                progress(f'剩余批次已进回收站：已保存$I/$R身份，逐文件核验{number}/702；第一批用户处置保持，未永久删除。')
                last = time.monotonic()
    assert sum((len(dirs) for _, dirs, _ in os.walk(payload))) == target['directory_count']
    assert Path(receipt['receipt']).exists() and payload.exists()
    previous_bin_entries_retained = all(((bin_path / row['name']).exists() for row in preflight['previousEntries']))
    assert previous_bin_entries_retained
    protected_after = check_protected()
    assert Path(receipt['receipt']).exists() and payload.exists()
    verified = {**receipt, 'verified': stamp(), 'file_count': len(rows), 'directory_count': target['directory_count'], 'logical_bytes': target['bytes'], 'suffix_counts': target['suffix_counts'], 'all_file_sha256_and_ids_match': True, 'previous_bin_entries_retained': True, 'policy_changed': False}
    write_json(HERE / 'recycle_verified_1.json', verified)
    final = {'completed': stamp(), 'archive_complete': True, 'cleanup_complete': True, 'user_accepted': True, 'all_protected_files_hashes_unchanged': protected_after, 'first_batch': {'source': str(OLD), 'file_count': 1209, 'logical_bytes': 61094517855, 'moved_to_recycle_bin_by_task': True, 'subsequently_manually_cleared_by_user': True, 'full_post_recycle_hash_verification_completed': False, 'no_restore_or_recreate': True, 'confirmation': '我清理了'}, 'second_batch': verified, 'total_workspaces_removed': 2, 'total_files': 1911, 'total_logical_bytes': 70813496556, 'iso_count': 57, 'partial_count': 10, 'task_called_permanent_delete_or_empty_bin': False, 'recycle_policy_changed': False, 'runtime_tested': False, 'game_runtime_tested': False, 'accepted_zip': str(FINAL), 'accepted_zip_sha256': sha(FINAL)}
    write_json(HERE / 'cleanup_completed_after_user_confirmation.json', final)
    report = f"# Jewelic Nightmare 验收归档与清理完成\n\n完成时间：{stamp()}{_ptp_config.value('text_data_3c9dc1ba86')}{FINAL}\n\nSHA256：{sha(FINAL)}\n\nEXE：{FINAL.with_suffix('') / 'Jewelic_Nightmare_SC_Patcher.exe'}\n\n全部{protected_after}{_ptp_config.value('text_data_4ddbede624')}{SKILL}{_ptp_config.value('text_data_5c7c99978e')}{HERE / '本作资料'}，不装入技能。原字体OTF、许可来源、共享编译工具、受保护提取结果及其他项目均保留。\n\n## 清理实际范围\n\n第一批：{OLD}{_ptp_config.value('text_data_1617586ce0')}{NEW}，702文件、{target['directory_count']}{_ptp_config.value('text_data_546ffa07d4')}"
    with (HERE / '验收归档与清理完成报告.md').open('x', encoding='utf-8') as stream:
        stream.write(report)
    progress(f"{_ptp_config.value('text_data_0f69621654')}{HERE / '验收归档与清理完成报告.md'}")
    print(json.dumps({'cleanup_complete': True, 'remaining_batch_verified_files': len(rows), 'protected_files_unchanged': protected_after, 'report': str(HERE / '验收归档与清理完成报告.md')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
