raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from collections import Counter
from layout_text import Planner
p = Planner()
rv = load(WORK / 'layout/phrase_review.json')
print('CUTS', Counter((b['rank'] for r in rv for b in r['breaks'])))
for r in rv[:20]:
    print(r['wrapped'])
for name in ('dbExChapter_01', 'dbExChapter_02', 'dbExMmsHint_01', 'dbOptionVoice_01', 'dbOptionVoiceEx_01'):
    v = [r for r in load(WORK / 'surface_discovery/gbnl_values.json') if name in r['file']]
    print(name, 'columns', Counter((r['column'] for r in v)))
    for r in v[:10]:
        print(r)
