"""Explicit semantic decisions for every initial nonstandard/short layout case."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
WORK = Path(_ptp_config.value('input_6d61474cdb'))
REPORT = Path(_ptp_config.value('input_1ce1ad7661'))
OWN = REPORT / 'agent_text'

def main():
    rows = json.loads((REPORT / 'translation-frozen.json').read_text(encoding='utf-8'))
    messages = {r['index']: r for r in rows if r['kind'] == 'message'}
    initial = json.loads((OWN / 'phrase-review-draft.json').read_text(encoding='utf-8'))
    fixes = _ptp_config.value('fixes_fa56148e4b')
    by_flat = {}
    for index, (layout, reason) in fixes.items():
        assert layout.replace('\n', '') == messages[index]['target_frozen'].replace('\n', ''), index
        by_flat[messages[index]['target_frozen']] = (layout, reason, index)
    overrides = {}
    for index, row in messages.items():
        if row['target_frozen'] in by_flat:
            overrides[str(index)] = by_flat[row['target_frozen']][0]
    (WORK / 'agent_text/wrap_overrides.json').write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
    decisions = []
    explicit_accept = {2908: 'The pause follows the completed statement and precedes an independent request; retain the ellipsis with the first line.', 3195: 'Ellipsis closes the self-description; the next clause describes being pulled into the ring, so the pause is semantic.', 7060: 'Ellipsis closes the temporal condition, followed by the request to hand over the ring.', 8245: "Ellipsis closes the observation of pain; the next line states the speaker's wish.", 8913: 'The ellipsis-only hesitation is deliberate before a complete declaration; do not rebalance or split its repeated marks.', 9027: 'Short acknowledgement and hesitation form an independent response, followed by the recognition of a missed opportunity.', 2323: 'The time heading is independent; 9-character name stress requires a separate final complete predicate after the source comma. Do not split a name or clause to force two rows.', 7525: 'The initial agreement, reason and consequence each form a meaningful clause. The stressed name prevents combining complete clauses; three uneven rows are retained.'}
    for r in initial:
        index = r['index']
        flat = messages[index]['target_frozen']
        if flat in by_flat:
            _, reason, origin = by_flat[flat]
            decision = 'corrected_semantic_boundary'
            if origin != index:
                reason += f' Identical frozen wording to reviewed record {origin}; preserve the separate record/page identity.'
        elif index in explicit_accept:
            decision = 'accepted_semantic_pause'
            reason = explicit_accept[index]
        else:
            assert all((b['reason'] in ('period_comma', 'other_punctuation') for b in r['breaks'])), r
            decision = 'accepted_existing_punctuation'
            reason = 'The short row is a complete utterance, subordinate/result clause, vocative, temporal/topic phrase or complete predicate at an existing suitable punctuation boundary. Uneven lengths are intentional; no phrase is split for balancing.'
        decisions.append({'index': index, 'initial_target': r['target'], 'decision': decision, 'reason': reason, 'final_target': overrides.get(str(index), r['target']), 'flattened_text_unchanged': True})
    audited = {d['index'] for d in decisions}
    assert all((int(k) in audited for k in overrides)), set(map(int, overrides)) - audited
    summary = {'initial_cases_reviewed': len(initial), 'manual_override_messages_including_identical_branches': len(overrides), 'unique_manual_layouts': len(by_flat), 'decisions': dict(Counter((d['decision'] for d in decisions))), 'line_balance_used': False, 'frozen_text_changed': False, 'all_initial_nonstandard_and_short_cases_reviewed': True, 'runtime_tested': False, 'details': decisions}
    (OWN / 'manual-wrap-decisions.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    with (OWN / 'progress.md').open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} 初稿149条短语/省略号破折号/短行已逐项审阅；20种语义断点修正传播到{len(overrides)}个独立分支记录，仅增删LF，保留故意长短不一的合适标点排法。\n")
    print({k: v for k, v in summary.items() if k != 'details'})
if __name__ == '__main__':
    main()
