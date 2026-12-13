"""Record manual phrase/ellipsis judgments; propagate only equal flat wording."""
import _ptp_source_config_b76081052e as _ptp_config
import json
from resume_intake import WORK, REPORT, save, progress

def main():
    rows = json.loads((REPORT / 'translation-frozen.json').read_text(encoding='utf-8'))
    messages = {r['index']: r for r in rows if r['kind'] == 'message'}
    name = next((r['target_frozen'] for r in rows if r['kind'] == 'shared_visible_candidate' and r['index'] == 0))
    path = WORK / 'wrap_overrides.json'
    overrides = json.loads(path.read_text(encoding='utf-8'))
    extra = _ptp_config.value('text_mapping_d54655d424')
    for i, target in extra.items():
        assert target.replace('\n', '') == messages[i]['target_frozen'], i
        overrides[str(i)] = target
    by_flat = {}
    for i, layout in overrides.items():
        assert layout.replace('\n', '') == messages[int(i)]['target_frozen'], i
        by_flat[layout.replace('\n', '')] = layout
    for i, row in messages.items():
        if row['target_frozen'] in by_flat:
            overrides[str(i)] = by_flat[row['target_frozen']]
    path.write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
    previous = json.loads((REPORT / 'phrase-wrap-review.json').read_text(encoding='utf-8'))
    review = {'initial_nonstandard_cases': len(previous), 'manual_overrides': len(overrides), 'policy': 'Only soft LF changes; do not split words/particles merely to equalize lengths. Ellipses/dashes and short utterances reviewed in context.', 'reviewed_initial': [{'index': r['index'], 'decision': 'manual boundary correction' if str(r['index']) in overrides else 'existing semantic/ellipsis boundary accepted'} for r in previous], 'short_utterances_retained': [{'index': 602, 'reason': "The initial hesitation '嗯……' is an independent utterance; do not rebalance."}, {'index': 6657, 'reason': 'Hesitation plus topic introduction precedes a complete predicate; unequal row lengths retained.'}], 'flat_equality_checked': True, 'branch_ids_and_page_boundaries_retained': True, 'runtime_tested': False}
    save('manual-wrap-review.json', review)
    print({'overrides': len(overrides), 'initial_cases_reviewed': len(previous)})
    progress(f'29项非普通标点断点及过短尾行已逐项审阅；{len(overrides)}条含分支重复消息采用手工断点，保留独立迟疑句；所有修改仅增删LF，不按行长均衡拆句。')
if __name__ == '__main__':
    main()
