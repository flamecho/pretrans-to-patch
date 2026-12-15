raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import io
import json
import sqlite3
import zipfile
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
releases = sorted(OUTPUT.glob('*Vinculum*.zip'))
assert len(releases) == 1, releases
baseline = releases[0]
database, = DATABASES.glob('*Vinculum*.zip')
record = dict(baseline=str(baseline), baseline_sha256=sha(baseline), database=str(database), database_sha256=sha(database), inputs=[dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p)) for p in sorted(SOURCE.glob('*.nsp'))], runtime_tested=False, image_text_excluded=True)
with zipfile.ZipFile(baseline) as z:
    assert z.testzip() is None
    record['baseline_members'] = [dict(path=i.filename, bytes=i.file_size) for i in z.infolist()]
    notes = {}
    for name in z.namelist():
        if name.endswith(('.json', '.txt', '.md')) and (not name.startswith('atmosphere/')):
            raw = z.read(name)
            notes[name] = raw.decode('utf-8-sig', 'replace')
            dest = WORK / 'baseline_notes' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    record['baseline_notes'] = notes
with zipfile.ZipFile(database) as z:
    record['database_members'] = z.namelist()
    member, = [n for n in z.namelist() if n.endswith('.sqlite')]
    raw = z.read(member, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
    db = sqlite3.connect(':memory:')
    db.deserialize(raw)
    record['database_schema'] = list(db.execute("select name,sql from sqlite_master where type='table'"))
    record['database_rows'] = db.execute('select count(*) from artificialtrans').fetchone()[0]
    record['database_samples'] = list(db.execute('select rowid,source,machineTrans,origin from artificialtrans limit 5'))
    record['database_notes'] = {name: z.read(name, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None).decode('utf-8-sig', 'replace')[:16000] for name in z.namelist() if name.endswith(('.txt', '.md', '.json', 'LICENSE'))}
    db.close()
save(WORK / 'intake.json', record)
save(DURABLE / '输入与基线.json', record)
log(f"确认本体及更新NSP、现有补丁{baseline.name}、译库{database.name}；译库{record['database_rows']}行，现有包{len(record['baseline_members'])}成员。本轮独立工作区，重新核验有效更新资源，保留旧补丁与提取结果。")
print(json.dumps({k: v for k, v in record.items() if k not in ('baseline_notes', 'database_samples')}, ensure_ascii=False, indent=2))
print('BASELINE_NOTES', list(record['baseline_notes']))
