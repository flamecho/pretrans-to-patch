"""Bind the reusable skill files to the accepted-case archive and frozen plan."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
SKILL = Path(_ptp_config.value('input_9b834bab83'))
REPORT = Path(_ptp_config.value('input_6a5f0053b8'))
CASE = SKILL / 'project-cases/souten-pc-20261206'
ARCHIVE = CASE / 'archive-manifest.json'
PLAN = REPORT / '回收计划.json'
LOCAL_TZ = timezone(timedelta(hours=8))
FILES = ['SKILL.md', 'references/native-pc-gdi-and-annotation-revisions.md', 'references/cases/souten-pc-20261206.md', 'references/reusable-assets.md', 'scripts/audit_annotation_removal.py', 'scripts/test_annotation_removal.py', 'scripts/recycle_only_native.cs']

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    manifest = json.loads(ARCHIVE.read_text(encoding='utf-8'))
    assert manifest['status'] == 'archived-verified'
    indexed = []
    for relative in FILES:
        path = SKILL / relative
        indexed.append({'path': str(path), 'sha256': digest(path), 'bytes': path.stat().st_size})
    manifest['skill_files_added_or_updated_for_this_case'] = indexed
    manifest['skill_validation'] = {'quick_validate': 'PASS', 'annotation_removal_tests': {'passed': 7, 'failed': 0}, 'recycle_only_native_helper': 'compiled with PowerShell Add-Type; read-only Recycle Bin state query passed'}
    save(ARCHIVE, manifest)
    archive_hash = digest(ARCHIVE)
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    listing = Path(plan['per_file_manifest'])
    assert digest(listing) == plan['per_file_manifest_sha256']
    assert plan['total_files'] == 511 and plan['total_bytes'] == 529953572
    plan['archive_manifest_sha256'] = archive_hash
    plan['reusable_skill_files'] = indexed
    plan['skill_validation'] = manifest['skill_validation']
    plan['plan_updated_at'] = datetime.now(LOCAL_TZ).isoformat(timespec='seconds')
    save(PLAN, plan)
    save(CASE / 'closeout' / '回收计划.json', plan)
    validation = json.loads((REPORT / '归档核验结果.json').read_text(encoding='utf-8'))
    validation['archive_manifest_sha256'] = archive_hash
    validation['skill_validation'] = manifest['skill_validation']
    validation['skill_files'] = indexed
    validation['user_acceptance'] = True
    validation['agent_runtime_tested'] = False
    save(REPORT / '归档核验结果.json', validation)
    save(CASE / 'closeout' / '归档核验结果.json', validation)
    stamp = datetime.now(LOCAL_TZ).isoformat(timespec='seconds')
    line = f'\n- {stamp} 已将通用GDI/注音修订经验、只读注音核验脚本和强制回收站工具纳入技能；manifest及清理计划哈希同步更新。\n'
    for path in (REPORT / '进度.md', REPORT.parent / '进度.md', Path(_ptp_config.value('input_5e9481cbb8'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(json.dumps({'status': 'PASS', 'archive_manifest_sha256': archive_hash, 'cleanup_inventory_sha256': plan['per_file_manifest_sha256'], 'skill_files': indexed}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
