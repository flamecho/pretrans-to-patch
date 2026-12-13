raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, json, re, collections, zipfile, sqlite3
sys.path.insert(0, _ptp_config.value('input_678b5e181f'))
import stcm2, extract_sully as E, extract_aux as A
w = Path(sys.argv[1])
roots = {k: w / 'unpacked' / k / 'SCRIPT' for k in ('base_story', 'patched_story')}
for key, root in roots.items():
    all_lines = []
    per = {}
    for num in sorted(set(E.STORY_FILES)):
        p = root / f'{num:03d}.DAT'
        if not p.exists():
            continue
        skip = ((480000, 510000),) if num == 1000 else ()
        ls = [E.strip_tags(x).strip() for x in E.extract(str(p), skip)]
        ls = [x for x in ls if x and E.TEXTY.search(x)]
        per[num] = len(ls)
        all_lines.extend(ls)
    dedup = []
    for x in all_lines:
        if not dedup or dedup[-1] != x:
            dedup.append(x)
    out = w / f'{key}_dialogue.txt'
    out.write_text('\n'.join(dedup) + '\n', encoding='utf-8-sig')
    print('TEXT', key, 'script_files', len(per), 'raw_rows', len(all_lines), 'dedup_rows', len(dedup), 'chars', sum(map(len, dedup)), 'first', dedup[:4])
for key in ('base_system', 'patched_system'):
    root = w / 'unpacked' / key
    names = A.glossary_names(str(roots['patched_story']))
    entries = A.parse_dictionary(str(root / 'DATABASE' / 'dbDictionary.gbin'), names)
    gdict = w / f'{key}_glossary.json'
    gdict.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nAUX', key, 'dictionary_names', len(names), 'dict_entries', len(entries))
    for i, e in enumerate(entries):
        text = e['name'] + ' ' + ''.join(e['desc'])
        if re.search('[\\u3040-\\u30ff]', text):
            print('JP_DICT', i, repr(e['name']), repr(''.join(e['desc'])[:140]))
    rows = []
    for g in sorted((root / 'DATABASE').glob('*.gstr')):
        for k, v in A.parse_gstr(str(g)):
            if v:
                rows.append((g.name, k, A.clean(v)))
    (w / f'{key}_gstr.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print('GSTR rows', len(rows), 'with kana', sum((bool(re.search('[\\u3040-\\u30ff]', r[2])) for r in rows)), 'with CJK', sum((bool(re.search('[\\u4e00-\\u9fff]', r[2])) for r in rows)))
    for r in rows:
        if re.search('[\\u3040-\\u30ff]', r[2]):
            print('JP_GSTR', r[0], r[1], repr(r[2]))
for key, root in roots.items():
    print('\nTAILS', key)
    for nm in ('050.DAT', '051.DAT', '1000.DAT'):
        p = root / nm
        if not p.exists():
            continue
        recs = stcm2.scan(str(p))
        rows = [r for r in recs if re.search('[\\u4e00-\\u9fff]', r[2]) and (not re.search('[\\u3040-\\u30ff]', r[2]))]
        print(nm, 'chinese parsed records', len(rows), 'last entries:')
        for r in rows[-20:]:
            print(r[0], r[3], r[4], r[5], r[6], repr(r[2][:120]))
