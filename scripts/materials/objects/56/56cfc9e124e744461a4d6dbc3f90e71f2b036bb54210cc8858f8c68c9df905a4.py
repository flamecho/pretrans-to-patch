"""Keep focused human review samples and a before/after change ledger."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from project import *
rows = load(WORK / 'layout/page_plans.json')
prior = load(WORK / 'iterations/pass1/layout/page_plans.json')
differences = []
for old, new in zip(prior, rows, strict=True):
    assert old['text'] == new['text'] and old['fields'] == new['fields']
    if old['wrapped'] != new['wrapped']:
        differences.append({'archive': new['archive'], 'file': new['file'], 'fields': new['fields'], 'before': old['wrapped'], 'after': new['wrapped']})
save(WORK / 'layout/refined_phrase_breaks.json', differences)
print('Refined pages', len(differences))
for x in differences[:70]:
    print(x['before'], '=>', x['after'])
for r in rows:
    if any((s in r['text'] for s in ('始终不肯看那婴儿一眼', '接住并弹开了劈', '隐瞒地把昨晚告诉我的那些', '要结婚的话只', '偶尔能感觉', '被封印在继承魔女之血'))):
        print('FOCUS', r['wrapped'])
print('Ranks', dict(Counter((b['rank'] for r in rows for b in r['breaks']))))
