import json, re, sqlite3
from collections import defaultdict, Counter
from project import WORK, save

def norm(x):
    return ''.join(re.sub('<br\\s*/?>', '', x, flags=re.I).split())

def main():
    records = [r for r in json.loads((WORK / 'managedui_table_records.json').read_text('utf-8')) if r['table'].endswith('.tips')]
    paired = defaultdict(dict)
    for r in records:
        paired[r['table'], r['row']][r['column']] = r
    db = sqlite3.connect(WORK / 'translation.sqlite')
    exact = {}
    normalized = defaultdict(list)
    for id, source, target in db.execute('select id,source,machineTrans from artificialtrans'):
        r = {'db_id': id, 'source': source, 'target': json.loads(target)['rengong']}
        exact[source] = r
        normalized[norm(source)].append(r)
    matches = []
    missing = []
    for (table, row), fields in paired.items():
        word = fields['word']['source']
        explain = fields['explain']['source']
        key = '【' + word + '】' + explain
        candidates = normalized.get(norm(key), [])
        if len({x['target'] for x in candidates}) == 1 and candidates:
            m = candidates[0]
            cut = re.match('^【([^】]*)】(.*)$', m['target'], re.S)
            if cut:
                matches.append({'table': table, 'row': row, 'word': word, 'explain': explain, **m, 'target_word': cut[1], 'target_explain': cut[2]})
            else:
                missing.append({'table': table, 'row': row, 'word': word, 'explain': explain, 'candidate': m})
        else:
            missing.append({'table': table, 'row': row, 'word': word, 'explain': explain, 'candidates': candidates})
    save(WORK / 'layout_glossary_combined_matches.json', matches)
    save(WORK / 'layout_glossary_combined_missing.json', missing)
    print('matched', len(matches), 'missing', len(missing), 'unique missing', len({m['explain'] for m in missing}))
    for r in missing:
        print(r['table'], r['row'], r['word'])
    for r in matches[:12]:
        print(r['word'], r['target_word'], r['target_explain'])
if __name__ == '__main__':
    main()
