"""Write durable archive manifest and acceptance/cleanup closure."""
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import argparse
import hashlib
import json
import shutil
ROOT = Path(_ptp_config.value('input_8c30a9956a'))
CLOSEOUT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_087cc10f22'))
CASE = SKILL / 'project-cases/digit-ns-20261206'
REPORT = ROOT / '解析报告/[NS-JP]数乱digit_软换行复核_20261206'

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def copy(path, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert digest(path) == digest(target)
    else:
        shutil.copyfile(path, target)
    assert digest(path) == digest(target)

def manifest():
    entries = []
    for path in sorted(CASE.rglob('*')):
        if path.is_file() and path.name != 'case-evidence-manifest.json':
            entries.append({'path': path.relative_to(CASE).as_posix(), 'bytes': path.stat().st_size, 'sha256': digest(path)})
    data = {'status': 'ARCHIVE_HASH_VERIFIED', 'recorded_at': now(), 'file_count': len(entries), 'bytes': sum((r['bytes'] for r in entries)), 'entries': entries}
    save(CASE / 'case-evidence-manifest.json', data)
    for entry in entries:
        assert digest(CASE / entry['path']) == entry['sha256']
    return data

def stage():
    for name in ('archive_digit_case.py', 'validate_digit_archive.py', 'recycle_digit_products.py', 'finish_digit_closeout.py', 'archive-validation.json', 'user-acceptance.json'):
        destination = CASE / 'closeout' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CLOSEOUT / name, destination)
        assert digest(CLOSEOUT / name) == digest(destination)
    data = manifest()
    save(CLOSEOUT / 'archive-precleanup-summary.json', {'status': 'ARCHIVE_READY_FOR_CLEANUP', 'case_directory': str(CASE), 'file_count': data['file_count'], 'bytes': data['bytes'], 'case_manifest_sha256': digest(CASE / 'case-evidence-manifest.json'), 'runtime_tested_by_agent': False, 'user_accepted': True})
    print(json.dumps({'status': 'ARCHIVE_READY_FOR_CLEANUP', 'files': data['file_count'], 'bytes': data['bytes']}, ensure_ascii=False))

def finish():
    receipt = json.loads((CLOSEOUT / 'cleanup-receipt.json').read_text('utf8'))
    assert receipt['status'] == 'OS_RECYCLE_VERIFIED'
    copy(CLOSEOUT / 'cleanup-receipt.json', CASE / 'closeout/cleanup-receipt.json')
    copy(CLOSEOUT / 'archive-precleanup-summary.json', CASE / 'closeout/archive-precleanup-summary.json')
    verification = json.loads((REPORT / 'final-package-verification.json').read_text('utf8'))
    installed = json.loads((REPORT / 'eden-installation.json').read_text('utf8'))
    assert digest(Path(verification['path'])) == verification['sha256']
    state = json.loads((REPORT / 'task-state.json').read_text('utf8'))
    state.update(status='USER_ACCEPTED_ARCHIVED_AND_RECYCLED', recorded_at=now(), final_release_accepted=True, user_acceptance_message='已验收', runtime_tested=False, pending=None, cleanup_performed=True, cleanup_receipt=str(CLOSEOUT / 'cleanup-receipt.json'), skill_case=str(CASE), durable_work_evidence=str(CLOSEOUT / 'durable-work-evidence'))
    save(REPORT / 'task-state.json', state)
    for report_path in (REPORT / '最终交付报告.md',):
        text = report_path.read_text('utf8')
        text += f"\n\n## 用户验收及归档清理补记\n\n{now()}{_ptp_config.value('text_data_899df78103')}{CASE}`。完整工作台账保存于`{CLOSEOUT / 'durable-work-evidence'}`。\n授权临时目录已移入Windows回收站，回执位于`{CLOSEOUT / 'cleanup-receipt.json'}`。\n成品ZIP和Eden现装补丁经清理前后核验一致。\n"
        report_path.write_text(text, encoding='utf8')
    old_state_path = ROOT / '解析报告/[NS-JP]数乱digit_补译字体排版_20261206/task-state.json'
    old_state = json.loads(old_state_path.read_text('utf8'))
    old_state.update(status='HISTORICAL_V110_SUPERSEDED_BY_USER_ACCEPTED_V111', recorded_at=now(), new_patch_created=True, current_release=str(verification['path']), current_release_sha256=verification['sha256'], latest_task_state=str(REPORT / 'task-state.json'), work_evidence_archived_to=str(CLOSEOUT / 'durable-work-evidence/font-and-translation'), runtime_tested=False)
    save(old_state_path, old_state)
    paths = '\n'.join(('- `' + path + '`' for path in receipt['targets']))
    text = f"# 数乱digit 验收归档与清理完成记录\n\n完成时间 {now()}\n\n用户已验收v1.1.1。正式补丁为`{verification['path']}`，SHA-256为`{verification['sha256']}`。\nEden安装位于`{installed['mod_directory']}{_ptp_config.value('text_data_127c8e89d7')}{CLOSEOUT / 'durable-work-evidence'}{_ptp_config.value('text_data_5a5e7b99ef')}{paths}\n\n共{receipt['totals']['files']:,}个文件、{receipt['totals']['directories']:,}个子目录，\n{receipt['totals']['bytes']:,}字节（{receipt['totals']['bytes'] / 1024 ** 3:.2f}{_ptp_config.value('input_41a7bc9101')}"
    (CLOSEOUT / '归档清理完成报告.md').write_text(text, encoding='utf8')
    copy(CLOSEOUT / '归档清理完成报告.md', CASE / 'closeout/归档清理完成报告.md')
    data = manifest()
    save(CLOSEOUT / 'final-archive-summary.json', {'status': 'ACCEPTED_ARCHIVED_CLEANUP_COMPLETE', 'completed_at': now(), 'skill_case': str(CASE), 'archive_files': data['file_count'], 'archive_bytes': data['bytes'], 'case_manifest_sha256': digest(CASE / 'case-evidence-manifest.json'), 'recycle_totals': receipt['totals'], 'accepted_patch_sha256': verification['sha256']})
    message = f"\n- {now()}《数乱digit》验收归档：Pretrans to Patch经验与源码归档完成，技能及归档验证通过；{len(receipt['targets'])}个临时目录、{receipt['totals']['files']:,}文件、{receipt['totals']['bytes']:,}字节已移入回收站且逐项核验；成品ZIP与Eden现装补丁哈希保持一致。\n"
    for path in (CLOSEOUT / '进度.md', Path(_ptp_config.value('input_7a12bc0f0e'))):
        with path.open('a', encoding='utf8') as stream:
            stream.write(message)
    print(json.dumps({'status': 'ACCEPTED_ARCHIVED_CLEANUP_COMPLETE', 'archive_files': data['file_count'], 'archive_bytes': data['bytes'], 'recycle_totals': receipt['totals']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'finish'))
    args = parser.parse_args()
    stage() if args.mode == 'stage' else finish()
