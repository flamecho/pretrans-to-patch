raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from collections import Counter
from layout_text import Planner, display_text, CLOSE, OPEN
p = Planner()
rows = load(WORK / 'layout/page_plans.json')
summary = Counter()
exceptions = []
for r in rows:
    if r['kind'] != 'B':
        continue
    assert all((b['rank'] < 4 for b in r['breaks'])), ('Non-phrase forced boundary requires review', r)
    parts = r['wrapped'].split('#n')
    start = 0
    scale = 1
    for i, part in enumerate(parts):
        visible = display_text(part)
        summary['rows'] += 1
        width = p.width(part, r['font'], scale_start=scale)
        assert width <= 616.001
        if i:
            assert visible[0] not in CLOSE
        if i < len(parts) - 1:
            assert visible[-1] not in OPEN
        marks = re.findall('#Scale\\[([^]]+)\\]', part)
        if marks:
            scale = float(marks[-1])
        if len(visible.strip('「」『』。！？，、…—―（） ')) < 3 and len(parts) > 1:
            exceptions.append({'archive': r['archive'], 'file': r['file'], 'fields': r['fields'], 'wrapped': r['wrapped'], 'row': i, 'width': width})
        start += len(part)
    for cut in r['breaks']:
        summary['rank_' + str(cut['rank'])] += 1
    cutpoints = {b['offset'] for b in r['breaks']}
    for term in p.protected:
        if not term or term not in r['text']:
            continue
        for match in re.finditer(re.escape(term), r['text']):
            assert not any((match.start() < cut < match.end() for cut in cutpoints)), (r, term)
    for match in CONTROL.finditer(r['text']):
        assert not any((match.start() < c < match.end() for c in cutpoints))
    assert flat(r['wrapped']) == r['text']
summary['short_rows_for_context'] = len(exceptions)
save(WORK / 'layout/semantic_audit.json', {'counts': dict(summary), 'checks': ['protected name/term spans', 'control atoms', 'no line-leading closing punctuation', 'actual final-font widths', 'exact wording'], 'method': 'lexicographic punctuation-first whole-page planning; width-forced phrase candidates reviewed with protected title terms, local grammatical dependencies and short-row diagnostics; no balance objective', 'manual_whole_corpus_proofread': False, 'runtime_tested': False})
save(WORK / 'layout/remaining_short_rows.json', exceptions)
print(dict(summary))
for r in exceptions[:12]:
    print(r['wrapped'])
progress('最终断点已冻结：排除姓名/术语内部断点、量词切分和句首禁则；保留有语义的短感叹及停顿，取消按字数平衡目标。正在写回最终资源。')
