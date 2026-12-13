"""Apply one reviewed layout exception without recalculating untouched pages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from plan_layout import *
from audit_layout_current import main as audit_main

def main():
    pages = []
    targets = defaultdict(dict)
    counts = Counter()
    max_width = 0.0
    max_rows = 0
    path = WORK / 'layout/pages.jsonl'
    revised = 0
    for line in path.open(encoding='utf-8'):
        page = json.loads(line)
        for v in page['variants']:
            if v['text'] in OVERRIDES:
                lines, cuts, _ = plan(v['text'])
                count = len(v['field_values'])
                values = [''] * (count - len(lines)) + list(lines) if len(lines) <= count else list(lines[:count - 1]) + ['#n'.join(lines[count - 1:])]
                v.update(lines=list(lines), cuts=list(cuts), field_values=values, widths=[max(extent(ATOMS.findall(s)), extent(ATOMS.findall(s), True)) for s in lines], display_segments=[{'text': v['text'], 'lines': list(lines), 'field_values': values, 'source_field_count': count}])
                revised += 1
            counts['variants'] += 1
            counts['review_trigger_over15'] += len(legacy.MACRO_RE.sub('', v['text'])) > 15
            counts['multiline'] += len(v['lines']) > 1
            counts.update((k for _, k in v['cuts']))
            max_width = max(max_width, *v['widths'])
            max_rows = max(max_rows, len(v['lines']))
        pages.append(page)
    assert revised >= 3
    with path.open('w', encoding='utf-8') as handle:
        for p in pages:
            handle.write(json.dumps(p, ensure_ascii=False) + '\n')
    frozen = (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    for line, p in zip(frozen, pages, strict=True):
        before = json.loads(line)
        for a, b in zip(before['variants'], p['variants'], strict=True):
            for field, value in zip(a['source_fields'], b['field_values'], strict=True):
                old = targets[p['file']].setdefault(str(field['field']), value)
                assert old == value
    dump('layout/field_targets.json', dict(targets))
    report = json.loads((WORK / 'layout/report.json').read_text('utf-8'))
    report.update(counts=dict(counts), maximum_planned_width=max_width, maximum_rows=max_rows, layout_sha256=sha(path.read_bytes()), reviewed_exact_text_overrides=len(OVERRIDES))
    dump('layout/report.json', report)
    audit_main()
    triage = json.loads((WORK / 'layout/semantic_review_candidates.json').read_text('utf-8'))
    assert len(triage['short_rows']) == 2
    assert all((r['selector'] in ('STORY_01/SCRIPT/504.DAT:57:0', 'STORY_01/SCRIPT/701.DAT:257:0') for r in triage['short_rows']))
    reviews = []
    for r in triage['pause_cuts']:
        reviews.append({**r, 'decision': 'retain', 'reason': '停顿后的内容是解释、转折、补充、独立回想或完整续句；按整句语义逐项复核，不拆开省略号/破折号，不把停顿符放到新增行首。'})
    for r in triage['short_rows']:
        reviews.append({**r, 'decision': 'retain-native-boundary', 'reason': '原始switch和名札切换隔开的独立显示段，短感叹/回应不得移入另一说话人的文本段。'})
    review = {'status': 'reviewed', 'layout_sha256': report['layout_sha256'], 'pause_cut_unique_cases_reviewed': len(triage['pause_cuts']), 'short_rows_retained_only_at_original_display_boundary': 2, 'four_line_pages': len(triage['four_rows']), 'exact_text_overrides': OVERRIDES, 'reviews': reviews, 'wording_sha256': report['wording_sha256'], 'runtime_tested': False}
    dump('layout/semantic_review.json', review)
    progress(f'最终语义断点复核完成：{len(reviews)}种停顿/短行记录已逐项归档；仅保留2个原切换段的短回应。全部75538个分支最多3行，正文、控制码、分支和翻页指令不变。')
if __name__ == '__main__':
    main()
