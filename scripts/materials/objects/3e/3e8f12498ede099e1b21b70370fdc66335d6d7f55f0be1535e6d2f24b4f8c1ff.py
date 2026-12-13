raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, re, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from story_intake import load, candidates
story, db, defaults, exact, clean = load()
rows = []
for r in story:
    if '<ruby=' in r['source'] or '<size=' in r['source'] or '<align=' in r['source']:
        method, matches = candidates(r, defaults, exact, clean)
        assert matches
        rows.append(dict(pid=r['pid'], sheet=r['sheet'], row=r['row'], source=r['source'], target=matches[0][2], method=method, db_id=matches[0][0]))
Path(__file__).with_name('candidates.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
for r in rows:
    if '<ruby=' in r['source'] or '<size=' in r['source']:
        print(json.dumps(r, ensure_ascii=False))
print('total', len(rows), 'ruby', sum(('<ruby=' in r['source'] for r in rows)), 'size', sum(('<size=' in r['source'] for r in rows)))
