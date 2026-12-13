raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, re, collections, json, zipfile, sqlite3
sys.path.insert(0, _ptp_config.value('input_b882644e38'))
import stcm2
w = Path(sys.argv[1])
JP = re.compile('[\\u3040-\\u30ff]')
CJK = re.compile('[\\u4e00-\\u9fff]')
for key in ('base_story', 'patched_story'):
    root = w / 'unpacked' / key / 'SCRIPT'
    counts = collections.Counter()
    jp = []
    samples = []
    changed = []
    files = sorted(root.rglob('*.DAT'))
    for f in files:
        recs = stcm2.scan(str(f))
        for off, L, text, cls, kind, seq, node in recs:
            counts[cls, kind] += 1
            if JP.search(text):
                jp.append((f.relative_to(root).as_posix(), off, cls, kind, node, text))
    print('\n', key, 'files', len(files), 'record classes', counts, 'JP-text', len(jp))
    for r in jp[:35]:
        print('JP', *r[:5], repr(r[5][:120]))
with open(w / 'cpk_members.json', encoding='utf-8') as f:
    mem = json.load(f)
for a, b in [('base_story', 'patched_story'), ('base_system', 'patched_system')]:
    A = {x['name']: x for x in mem[a]['members']}
    B = {x['name']: x for x in mem[b]['members']}
    diff = [n for n in A.keys() | B.keys() if n not in A or n not in B or A[n]['sha256'] != B[n]['sha256']]
    print('\nDIFF', a, b, 'changed', len(diff), '/', len(A), 'names', diff[:80])
zip_path = Path(_ptp_config.value('input_b89271d651'))
with zipfile.ZipFile(zip_path) as z:
    db = z.read('Sullyland Nursery Rhyme.sqlite')
conn = sqlite3.connect(':memory:')
conn.deserialize(db)
rows = conn.execute('select id,source,machineTrans,origin from artificialtrans where source is not null').fetchall()
print('\nDB rows', len(rows))
for row in rows[:5]:
    print('DBROW', row)
