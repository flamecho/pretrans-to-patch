raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, re, sys, collections
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scan_text import read_db

def norm(s):
    return re.sub('[\\u3000\\s]+', '', re.sub('<[^>]+>', '', s))

def main():
    rows = read_db()
    lookup = collections.defaultdict(list)
    for i, s, t, origin in rows:
        if t:
            lookup[norm(s)].append(dict(db_id=i, source=s, target=t))
    c = json.loads((ROOT / 'native_ui/chapter_parsed.json').read_text(encoding='utf8'))
    out = []
    for g in c['grids']:
        headers = g['rows'][g['header_row']]['cells']
        f = Path(g['name']).name
        for j, r in enumerate(g['rows']):
            if j == g['header_row']:
                continue
            for k, (h, s) in enumerate(zip(headers, r['cells'])):
                if not s:
                    continue
                if f == 'Character.csv' and h == 'NameText' or (f in ('Sound.csv', 'SceneGallery.csv') and h == 'Title'):
                    out.append(dict(grid=f, row=j, index=r['index'], col=k, field=h, source=s, candidates=lookup.get(norm(s), [])))
    (ROOT / 'native_ui/display_candidates.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
    print('fields', len(out), 'found', sum((bool(x['candidates']) for x in out)))
    print('title unmatched')
    for x in out:
        if x['grid'] == 'SceneGallery.csv' and (not x['candidates']):
            print(x['row'], repr(x['source']))
    print('title matches')
    for x in out:
        if x['grid'] == 'SceneGallery.csv' and x['candidates']:
            print(x['row'], x['source'], x['candidates'][0]['target'])
if __name__ == '__main__':
    main()
