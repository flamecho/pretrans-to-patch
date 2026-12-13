raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, re, json, collections, zipfile, sqlite3, hashlib
sys.path.insert(0, _ptp_config.value('input_ae33821c11'))
import stcm2
w = Path(sys.argv[1])
ZH = re.compile('[\\u4e00-\\u9fff]')
JP = re.compile('[\\u3040-\\u30ff]')
for key in ('base_story', 'patched_story'):
    lines = (w / f'{key}_dialogue.txt').read_text(encoding='utf-8-sig').splitlines()
    print('TEXTCLASS', key, 'rows', len(lines), 'jp', sum((bool(JP.search(x)) for x in lines)), 'zh', sum((bool(ZH.search(x)) for x in lines)), 'zh_no_kana', sum((bool(ZH.search(x)) and (not JP.search(x)) for x in lines)), 'empty', sum((not x for x in lines)))
root = w / 'unpacked' / 'patched_story' / 'SCRIPT'
allw = []
for p in root.rglob('*.DAT'):
    for off, L, s, cls, kind, seq, node in stcm2.scan(str(p)):
        if s.startswith('#W25['):
            allw.append((p.relative_to(root).as_posix(), off, cls, kind, node, s))
print('WRAPPERS', len(allw), 'with kana', sum((bool(JP.search(x[5])) for x in allw)), 'noZHCJK', sum((not ZH.search(x[5]) for x in allw)), 'unique', len({x[5] for x in allw}), 'with Name macro', sum(('#Name[' in x[5] for x in allw)))
(w / 'wrapper_rows.json').write_text(json.dumps([{'file': x[0], 'offset': x[1], 'class': x[2], 'kind': x[3], 'node': x[4], 'text': x[5]} for x in allw], ensure_ascii=False, indent=2), encoding='utf-8')
for x in allw[:12]:
    print('WRAP_SAMPLE', x[0], x[1], repr(x[5][:200]))
pdb = Path(_ptp_config.value('input_91f390ea6a'))
with zipfile.ZipFile(pdb) as z:
    db = sqlite3.connect(':memory:')
    db.deserialize(z.read('Sullyland Nursery Rhyme.sqlite'))
    rows = db.execute('select id,source,machineTrans from artificialtrans where source is not null').fetchall()
print('DB', len(rows))

def norm(s):
    s = re.sub('#Name\\[\\d+\\]', '', s)
    s = s.replace('\u3000', ' ').replace('\xa0', ' ')
    s = re.sub('\\s+', '', s)
    return s.strip()
exact = {}
normdb = {}
for rid, src, tr in rows:
    try:
        zh = json.loads(tr or '{}').get('rengong', '')
    except:
        zh = ''
    exact.setdefault(src, []).append((rid, zh))
    normdb.setdefault(norm(src), []).append((rid, src, zh))
miss = []
hits = collections.Counter()
matched = []
for f, off, cls, kind, node, s in allw:
    inner = s[len('#W25[]'):]
    if inner.endswith('#WEnd[]'):
        inner = inner[:-8]
    key = norm(inner)
    found = normdb.get(key)
    if not found:
        miss.append((f, off, inner))
        continue
    hits['candidate'] += 1
    if len(found) > 1:
        hits['ambiguous'] += 1
    matched.append((f, off, inner, found[0][0], found[0][1]))
print('WRAP_DB_NORM', hits, 'missing', len(miss))
for x in miss[:40]:
    print('MISSING_WRAP', x[0], x[1], repr(x[2][:250]))
(w / 'wrapper_db_matches.json').write_text(json.dumps([{'file': f, 'offset': o, 'translation': s, 'db_id': rid, 'source': source} for f, o, s, rid, source in matched], ensure_ascii=False, indent=2), encoding='utf-8')
for key in ('base_system', 'patched_system'):
    entries = json.loads((w / f'{key}_glossary.json').read_text(encoding='utf-8'))
    gstr = json.loads((w / f'{key}_gstr.json').read_text(encoding='utf-8'))
    print('AUXSTATE', key, 'dict', len(entries), 'dict_zh', sum((bool(ZH.search(e['name'] + ''.join(e['desc']))) for e in entries)), 'dict_jp', sum((bool(JP.search(e['name'] + ''.join(e['desc']))) for e in entries)), 'gstr', len(gstr), 'gstr_jp', sum((bool(JP.search(x[2])) for x in gstr)), 'gstr_zh_nojp', sum((bool(ZH.search(x[2])) and (not JP.search(x[2])) for x in gstr)))
    print('DICT_SAMPLE', [(e['name'], ''.join(e['desc'])[:50]) for e in entries[:3]])
    print('GSTR_SAMPLE', [x for x in gstr[:4]])
A = json.loads((w / 'base_system_gstr.json').read_text(encoding='utf-8'))
B = json.loads((w / 'patched_system_gstr.json').read_text(encoding='utf-8'))
ma = {(a, b): c for a, b, c in A}
mb = {(a, b): c for a, b, c in B}
diff = [(k, ma.get(k), mb.get(k)) for k in ma.keys() | mb.keys() if ma.get(k) != mb.get(k)]
print('GSTR_DIFF', len(diff), 'of', len(ma), 'entries')
for x in diff[:50]:
    print('GDIFF', x)
