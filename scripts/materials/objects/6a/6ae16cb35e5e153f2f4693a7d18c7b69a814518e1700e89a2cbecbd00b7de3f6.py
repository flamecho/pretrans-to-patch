raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from collections import Counter
from layout_text import Planner, display_text
p = Planner()
rows = load(WORK / 'layout/page_plans.json')
rv = load(WORK / 'layout/phrase_review.json')
print('ROWS', len(rows), 'unique phrase', len({r['wrapped'] for r in rv}))
counts = Counter()
for r in rv:
    for b in r['breaks']:
        if b['rank'] >= 2:
            at = b['offset']
            counts[b['rank'], r['text'][max(0, at - 7):at] + '|' + r['text'][at:at + 7]] += 1
print('PHRASE_GROUPS', len(counts), Counter((k[0] for k in counts)))
for (rank, cut), n in counts.most_common(70):
    print(rank, n, cut)
print('GSTR')
for r in load(WORK / 'baseline_audit/tables.json'):
    print(r)
print('REMAINING unique')
v = {r['source']: r for r in load(WORK / 'baseline_audit/other_japanese_fields.json')}
for t, r in v.items():
    print(hex(r['opcode']), r['file'], repr(t))
progress('恢复后已完成全量正文首轮有限行数规划，姓名变量按展开宽度计算；进入句中断点、字体原生读取及界面表回写复核。')
