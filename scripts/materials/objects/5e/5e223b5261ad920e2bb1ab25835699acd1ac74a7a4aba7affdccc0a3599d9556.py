"""Record interrupted recycle retention accurately; perform no further cleanup."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from archive_jewelic import CASE, FINAL, HERE, NEW, OLD, SKILL, progress, sha, stamp, write_json

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def main():
    assert not (HERE / '归档完成与清理异常报告.md').exists()
    plan = read(HERE / 'recycle_plan.json')
    bin_path = Path(read(HERE / 'recycle_preflight_0.json')['binPath'])
    assert not OLD.exists() and NEW.exists()
    assert not (bin_path / '$IT3CJ1J').exists() and (not (bin_path / '$RT3CJ1J').exists())
    assert not (HERE / 'recycle_intent_1.json').exists()
    records = read(HERE / 'archive_manifest.json')['records']
    for row in records:
        path = Path(row['destination'])
        assert sha(path) == row['sha256']
        if row.get('gzip'):
            with gzip.open(path, 'rb') as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['source_sha256']
    protected = read(HERE / 'protected_before.json')
    for row in protected:
        path = Path(row['path'])
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256'], path
    with gzip.open(Path(plan['targets'][1]['listing']), 'rt', encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    actual = {p.relative_to(NEW).as_posix(): p for p in NEW.rglob('*') if p.is_file()}
    assert set(actual) == {r['path'] for r in rows}
    for row in rows:
        stat = actual[row['path']].stat()
        assert (stat.st_size, stat.st_mtime_ns, stat.st_ino) == (row['bytes'], row['mtime_ns'], row['file_id'])
    with gzip.open(Path(plan['targets'][0]['listing']), 'rt', encoding='utf-8') as stream:
        initial = [json.loads(line) for line in stream]
    missing = 'gui_tests_v120_b/reordered_joliet_safe_relocation_输出.iso'
    preceding_count = next((i for i, r in enumerate(initial) if r['path'] == missing))
    before = read(HERE / 'recycle_preflight_0.json')['previousEntries']
    old_bin_entries_present = all(((bin_path / r['name']).exists() for r in before))
    state = {'recorded': stamp(), 'archive_complete': True, 'user_accepted': True, 'cleanup_complete': False, 'further_recycling_paused': True, 'archive_records_verified': len(records), 'protected_files_hashes_unchanged': len(protected), 'accepted_zip': str(FINAL), 'accepted_zip_sha256': sha(FINAL), 'first_target': {'path': str(OLD), 'native_recycle_completed': read(HERE / 'recycle_shell_result_0.json'), 'receipt_and_payload_were_observed': True, 'receipt_name': '$IT3CJ1J', 'payload_name': '$RT3CJ1J', 'receipt_and_payload_present_now': False, 'source_path_present_now': False, 'full_post_recycle_verification_completed': False, 'verified_prefix_file_count_before_missing_path': preceding_count, 'first_missing_path': missing, 'recoverability_confirmed': False, 'file_count_before_move': plan['targets'][0]['file_count'], 'logical_bytes_before_move': plan['targets'][0]['bytes']}, 'second_target': {'path': str(NEW), 'not_moved': True, 'all_702_file_id_size_mtime_unchanged': True, 'file_count': len(rows), 'logical_bytes': plan['targets'][1]['bytes']}, 'previous_bin_entries_still_present': old_bin_entries_present, 'cause': 'Unknown: a previously observed recycle receipt/payload disappeared during content readback.', 'permanent_delete_or_empty_bin_called_by_this_task': False, 'recycle_policy_changed': False, 'game_runtime_tested': False, 'runtime_tested': False, 'source_note': 'finish_jewelic.py gained receipt/journal checkpoints after the incident; those additions were not rerun against the missing batch.'}
    write_json(HERE / 'archive_and_cleanup_status.json', state)
    subprocess.run([os.sys.executable, '-X', 'utf8', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], check=True)
    linked = [SKILL / 'SKILL.md', SKILL / 'references/psp-authenticated-cache-and-wrap-review.md', SKILL / 'references/cases/jewelic-nightmare-psp-20261207.md', SKILL / 'references/soft-wrap-and-versioned-release.md', SKILL / 'references/palette-fixed-cell-font-rasterization.md', CASE / 'SOURCE-NOTES.md']
    for path in linked:
        for target in re.findall('\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            if not target.startswith(('http:', 'https:', '#')):
                assert (path.parent / target.split('#')[0]).exists(), (path, target)
    for path in CASE.rglob('*.py'):
        compile(path.read_text('utf-8-sig'), str(path), 'exec')
    final_notes = HERE / '最终技能说明快照'
    final_notes.mkdir()
    for path in linked:
        destination = final_notes / path.relative_to(SKILL)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
    write_json(HERE / 'skill_edits_final.json', {'files': [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in linked], 'skill_validation': True, 'relative_links_valid': True, 'python_snapshots_compile': True})
    report = f"# Jewelic Nightmare 归档完成与清理异常报告\n\n记录时间：{stamp()}。用户已验收软换行v1.0.1。技能归档已完成；清理未全部完成，剩余批次暂停。\n\n## 成品与保护范围\n\n正式ZIP：{FINAL}\n\nSHA256：{sha(FINAL)}\n\nEXE：{FINAL.with_suffix('') / 'Jewelic_Nightmare_SC_Patcher.exe'}\n\n全部{len(protected)}{_ptp_config.value('text_data_7130957e98')}{SKILL}{_ptp_config.value('text_data_a2ba7289f6')}{len(records)}项归档复制均重新校验通过。完整冻结译文和软行审校记录压缩保存在{HERE / '本作资料'}{_ptp_config.value('text_data_ad2430c1ec')}{OLD}{_ptp_config.value('text_data_b3196e7597')}{preceding_count}文件通过内容/身份核对，但读取{missing}{_ptp_config.value('text_data_cd5c2ef642')}{old_bin_entries_present}。本报告不将未知原因归咎于用户或任何进程。\n\n第二批：{NEW}{_ptp_config.value('text_data_80fd5955d8')}"
    (HERE / '归档完成与清理异常报告.md').write_text(report, 'utf-8')
    closeout = CASE / 'closeout'
    closeout.mkdir(exist_ok=True)
    for path in HERE.iterdir():
        if path.is_file() and path.suffix in {'.py', '.ps1', '.cs', '.json', '.gz', '.txt', '.md'}:
            shutil.copyfile(path, closeout / path.name)
    sums = ''.join((f'{sha(p)}  {p.relative_to(CASE).as_posix()}\n' for p in sorted(CASE.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS.txt'))
    (CASE / 'SHA256SUMS.txt').write_text(sums, 'utf-8')
    progress(f"{_ptp_config.value('text_data_eb31d0e7ad')}{HERE / '归档完成与清理异常报告.md'}")
    print(json.dumps({'archive_complete': True, 'cleanup_complete': False, 'protected_files_unchanged': len(protected), 'first_batch_postverified_prefix': preceding_count, 'second_batch_preserved': len(rows), 'report': str(HERE / '归档完成与清理异常报告.md')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
