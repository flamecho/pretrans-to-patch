raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from layout_text import display_text, CONTROL
from collections import Counter
rows = load(WORK / 'layout/page_plans.json')
review = load(WORK / 'layout/phrase_review.json')
for r in review[:40]:
    print(r['wrapped'])
print('RANKS', Counter((b['rank'] for r in rows for b in r['breaks'])))
short = []
special = []
for r in rows:
    parts = r['wrapped'].split('#n')
    if len(parts) > 1 and any((len(CONTROL.sub('', p).strip('「」『』。，？！…—―（） ')) < 3 for p in parts)):
        short.append(r)
    if any((b['rank'] == 3 for b in r['breaks'])):
        special.append(r)
save(WORK / 'layout/short_fragments.json', short)
print('SHORT', len(short))
for r in short[:30]:
    print(r['wrapped'])
print('DASH_AFTER', [r['wrapped'] for r in special if any((c in r['wrapped'] for c in ('—#n', '―#n')))][:35])
