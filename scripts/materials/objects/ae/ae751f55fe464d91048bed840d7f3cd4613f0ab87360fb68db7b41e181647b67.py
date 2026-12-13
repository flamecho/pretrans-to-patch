raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
from collections import Counter
import UnityPy, sqlite3, json
w = Path(_ptp_config.value('input_f7165c1925'))
donors = {}
for rel in ('Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00'):
    e = UnityPy.load(str(w / 'original' / rel))
    for o in e.objects:
        if o.type.name == 'MonoBehaviour' and o.serialized_type.nodes:
            sid = o.serialized_type.script_id.hex()
            donors[sid] = o.serialized_type.nodes
print('DONOR SCHEMAS', len(donors))
e = UnityPy.load(str(w / 'original/Data/data.unity3d'))
summary = Counter()
failed = Counter()
found = []
for o in e.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    sid = o.serialized_type.script_id.hex()
    try:
        t = o.read_typetree(nodes=donors.get(sid), check_read=False)
        summary[sid, 'donor' if sid in donors else 'native'] += 1
        if 'm_text' in t or 'm_Text' in t:
            found.append({'file': o.assets_file.name, 'id': o.path_id, 'tree': t})
    except Exception as err:
        failed[sid] += 1
print('PARSED', sum(summary.values()), 'FAILED', sum(failed.values()), 'WIDGETS', len(found))
(w / 'reports/data_recovered_widgets.json').write_text(json.dumps(found, ensure_ascii=False, indent=2), encoding='utf-8')
(w / 'reports/schema_recovery.json').write_text(json.dumps({'parsed': sum(summary.values()), 'failed': sum(failed.values()), 'failed_types': dict(failed), 'widgets': len(found)}, indent=2), encoding='utf-8')
p = next((w / 'database').glob('*.sqlite'))
db = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)
print('TABLES', db.execute("select name,sql from sqlite_master where type='table'").fetchall())
for row in db.execute('select * from artificialtrans limit 3'):
    print(repr(row)[:1000])
db.close()
