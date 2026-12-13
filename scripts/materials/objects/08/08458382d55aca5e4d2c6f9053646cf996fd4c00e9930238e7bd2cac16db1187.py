raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, re, json, collections, sqlite3, zipfile
w = Path(sys.argv[1])
jp = re.compile('[\\u3040-\\u30ff]')
cjk = re.compile('[\\u4e00-\\u9fff]')

def norm(s):
    return re.sub('\\s+', '', s.replace('\u3000', ' ').replace('\xa0', '')).strip()
wr = json.loads((w / 'wrapper_rows.json').read_text(encoding='utf-8'))
dbzip = Path(_ptp_config.value('input_3522dc0cad'))
with zipfile.ZipFile(dbzip) as z:
    c = sqlite3.connect(':memory:')
    c.deserialize(z.read('Sullyland Nursery Rhyme.sqlite'))
    trs = {}
    for rid, src, tr in c.execute('select id,source,machineTrans from artificialtrans where source is not null'):
        try:
            zh = json.loads(tr or '{}').get('rengong', '')
        except:
            zh = ''
        if zh:
            trs.setdefault(norm(zh), []).append((rid, src, zh))
missing = []
ambiguous = 0
hits = 0
for row in wr:
    s = row['text']
    inner = s[len('#W25[]'):]
    if inner.endswith('#WEnd[]'):
        inner = inner[:-7]
    key = norm(inner)
    found = trs.get(key)
    if not found:
        missing.append((row['file'], row['offset'], inner))
    else:
        hits += 1
        ambiguous += len(found) > 1
print('WRAPPERS', len(wr), 'translation_value_hits', hits, 'missing', len(missing), 'ambiguous_rows', ambiguous, 'unique_wrapped', len({norm(r['text'][6:-7] if r['text'].endswith('#WEnd[]') else r['text'][6:]) for r in wr}))
for x in missing[:80]:
    print('WRAP_MISS', x[0], x[1], repr(x[2][:200]))
for key in ('base_system', 'patched_system'):
    rows = json.loads((w / f'{key}_gstr.json').read_text(encoding='utf-8'))
    by = collections.defaultdict(list)
    for file, id, text in rows:
        if file not in ('strDebug.gstr', 'strTest.gstr', 'strNgWord.gstr') and (jp.search(text) or cjk.search(text)):
            by[file].append((id, text))
    print('\nACTIVE', key)
    for file, items in by.items():
        print(file, 'visible candidates', len(items), 'JP', sum((bool(jp.search(t)) for _, t in items)), 'Chinese-only', sum((bool(cjk.search(t)) and (not jp.search(t)) for _, t in items)))
    if key == 'patched_system':
        arr = []
        for file, items in by.items():
            for id, text in items:
                if jp.search(text):
                    arr.append({'file': file, 'id': id, 'text': text})
        (w / 'active_ui_japanese.json').write_text(json.dumps(arr, ensure_ascii=False, indent=2), encoding='utf-8')
        print('Japanese sample')
        for row in arr[:150]:
            print(row['file'], row['id'], repr(row['text']))
entries = json.loads((w / 'patched_system_glossary.json').read_text(encoding='utf-8'))
print('\nDICT_RESIDUAL')
for i, e in enumerate(entries):
    if jp.search(e['name'] + ''.join(e['desc'])):
        print(i, repr(e['name']), repr(''.join(e['desc'])))
