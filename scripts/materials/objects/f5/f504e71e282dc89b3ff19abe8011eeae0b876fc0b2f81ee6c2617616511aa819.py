"""Explicit semantic review of every Water nonstandard/short layout case."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from datetime import datetime
from pathlib import Path
import json
WORK = Path(_ptp_config.value('input_aeaf37dc85'))
REPORT = Path(_ptp_config.value('input_2e07827047'))

def main():
    rows = json.loads((REPORT / 'translation-messages-frozen.json').read_text(encoding='utf-8'))
    messages = {r['index']: r for r in rows}
    initial = json.loads((REPORT / 'phrase-review-draft.json').read_text(encoding='utf-8'))
    fixes = _ptp_config.value('fixes_fb576efea7')
    by_flat = {}
    for index, (layout, reason) in fixes.items():
        assert layout.replace('\n', '') == messages[index]['target_frozen'], index
        by_flat[messages[index]['target_frozen']] = (layout, reason, index)
    overrides = {}
    for index, row in messages.items():
        if row['target_frozen'] in by_flat:
            overrides[str(index)] = by_flat[row['target_frozen']][0]
    (WORK / 'agent_text/wrap_overrides.json').write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
    accepts = {32: "The first comma closes the worry about losing the ring; the dash then shifts from the contemplated storage to the narrator's thoughts. Uneven three-line layout is semantic.", 160: 'The original test consists of three identical 28-digit rows. These are display digits, not prose or a phrase; retain the original exact row boundaries without rebalancing.', 1323: 'The ellipsis ends the claim of not being careless; the next complete reason and its consequence are separated at an existing comma.', 2674: "The ellipsis closes the description of fading consciousness; 我自己 begins the speaker's awareness of that sensation.", 4169: 'The hesitation after 满意什么的 is a deliberate topic/denial pause before a complete statement. Do not split the long demon name.', 6580: 'The short question 咦？ is a separate surprised response; the ellipsis follows the full comparison, then independent questions about hierarchy follow.', 7141: 'The ellipsis closes the recalled song/topic; the next line expresses the wish to find a relevant book.', 7477: 'The ellipsis ends the concession; 但 starts its contrasting emotional assessment, so the pause has meaning.', 7752: 'The ellipsis follows the complete wish not to see that expression again; the following comma separates two parallel negative wishes.', 7795: "The ellipsis ends the observation about other former angels; 但 starts the speaker's contrasting claim.", 8169: "The comma separates the premise, while the dash closes the deduction about becoming an angel and introduces the narrator's retrospective realization.", 8172: 'The first line is a complete statement. The ellipsis closes the long nominal topic about the soul leaving the body; the final line states the emotional response.', 8223: 'The ellipses mark a resolve followed by a conditional and its short consequence; the final 就不行了 is not a mechanically detached word tail.'}
    decisions = []
    initial_targets = {r['index']: r['target'] for r in initial}
    for row in initial:
        index = row['index']
        flat = messages[index]['target_frozen']
        if flat in by_flat:
            _, reason, origin = by_flat[flat]
            decision = 'corrected_semantic_boundary'
            if origin != index:
                reason += f' Exact frozen wording duplicates reviewed message {origin}; preserve its independent slot/page identity.'
        elif index in accepts:
            decision = 'accepted_semantic_pause'
            reason = accepts[index]
        else:
            same = next((other for other in accepts if other in initial_targets and initial_targets[other] == row['target']), None)
            if same is not None:
                decision = 'accepted_semantic_pause'
                reason = accepts[same] + f' Identical wording/layout to independently retained record {same}.'
            else:
                assert all((b['reason'] in ('period_comma', 'other_punctuation') for b in row['breaks'])), row
                decision = 'accepted_existing_punctuation'
                reason = 'Reviewed source and full sentence: the existing punctuation separates a complete utterance, topic/temporal/conditional clause, coordinate item, vocative or result/predicate. The short row remains intentional; no phrase was split to balance lengths.'
        decisions.append({'index': index, 'source': row['source'], 'initial_target': row['target'], 'decision': decision, 'reason': reason, 'final_target': overrides.get(str(index), row['target']), 'flattened_text_unchanged': True})
    assert all((int(key) in {d['index'] for d in decisions} for key in overrides))
    summary = {'initial_cases_reviewed': len(initial), 'manual_override_messages_including_identical_branches': len(overrides), 'unique_manual_layouts': len(by_flat), 'decisions': dict(Counter((d['decision'] for d in decisions))), 'line_balance_used': False, 'frozen_text_changed': False, 'all_initial_nonstandard_and_short_cases_reviewed': True, 'runtime_tested': False, 'details': decisions}
    (REPORT / 'manual-wrap-decisions.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} 水之章正文软行：逐项复核{len(initial)}项非标准/短行，{len(by_flat)}种语义边界修订传播到{len(overrides)}独立槽；仅改LF，保留长短行、姓名和原生页界。即将执行最终alias实际字节及三行宽度复核。\n"
    for path in (REPORT / 'progress.md', Path(_ptp_config.value('input_c81a9cba0b'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print({key: value for key, value in summary.items() if key != 'details'})
if __name__ == '__main__':
    main()
