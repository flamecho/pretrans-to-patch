"""Apply the explicitly reviewed sentence without rerunning unchanged plans."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from project import *
from reviewed_cases import reviewed_plan
from layout_text import Planner
p = Planner()
rows = load(WORK / 'layout/page_plans.json')
changes = []
stats = Counter()
review = []
for row in rows:
    if row['kind'] != 'B':
        continue
    fixed = reviewed_plan(row['text'])
    if fixed is not None:
        before = row['wrapped']
        row['wrapped'], row['breaks'] = p.plan(row['text'], row['font'])
        changes.append({'archive': row['archive'], 'file': row['file'], 'fields': row['fields'], 'before': before, 'after': row['wrapped'], 'reason': 'keep 摇尾巴 and the whole noun phrase; three semantic rows'})
    assert flat(row['wrapped']) == row['text']
    assert all((b['rank'] < 4 for b in row['breaks'])), row
    stats['pages'] += 1
    stats['soft_breaks'] += row['wrapped'].count('#n')
    stats['rows_' + str(row['wrapped'].count('#n') + 1)] += 1
    stats['phrase_breaks'] += sum((b['rank'] >= 2 for b in row['breaks']))
    if any((b['rank'] >= 2 for b in row['breaks'])):
        review.append(row)
assert len(changes) == 2
save(WORK / 'layout/page_plans.json', rows)
save(WORK / 'layout/phrase_review.json', review)
save(WORK / 'layout/manual_semantic_review.json', changes)
save(WORK / 'layout/proof.json', {'counts': dict(stats), 'frozen_sha256': sha((WORK / 'text/frozen_pages.json').read_bytes()), 'plans_sha256': sha((WORK / 'layout/page_plans.json').read_bytes()), 'runtime_tested': False})
progress('两份重复句已按语义单独处理：在“抚摸着”后及逗号处分为三行，保持“摇尾巴”及完整姓名修饰语；全文无词内强制切分断点。')
for change in changes:
    print(change['after'])
