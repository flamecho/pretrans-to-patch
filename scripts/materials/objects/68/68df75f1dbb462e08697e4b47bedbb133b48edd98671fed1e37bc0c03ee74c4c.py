"""Freeze the last exact, contextual wrap decisions without changing wording.

No global row-count exception is introduced: each deviation is tied to the
original text, previous review and exact proposed rows in the readback ledger.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import copy
import json
import re
from collections import Counter
from pathlib import Path
import plan_story_soft_wraps_20261204 as p
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
REPLAY_LINES = _ptp_config.value('replay_lines_b4520da46a')
REPLAY_REASONS = _ptp_config.value('replay_reasons_19592aec16')

def write_new(path: Path, value: object) -> None:
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')

def main():
    metrics = p.Metrics(WORK / 'production_fonts_20261204_r5')
    story_input = AUDIT / 'story_soft_wrap_plan_20261204_r5.json'
    queue_input = AUDIT / 'story_soft_wrap_review_queue_20261204_r5.json'
    story_output = AUDIT / 'story_soft_wrap_plan_20261204_r6.json'
    replay_input = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r3.json'
    replay_output = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r4.json'
    report_path = AUDIT / 'remaining_semantic_wrap_finalization_20261204.json'
    for path in [story_output, replay_output, report_path]:
        if path.exists():
            raise FileExistsError(path)
    story = p.read_json(story_input)
    queue = p.read_json(queue_input)
    assert len(queue['items']) == 8
    by_location = {x['location']: x for x in story['items']}
    story_decisions = []
    special = 's_sp_if05.txt:*start:texts[98]'
    for queued in queue['items']:
        item = by_location[queued['location']]
        assert item == queued
        if item['location'] == special:
            lines = ['我仿佛看到了天降救星，双眼闪闪发光；', '与之形成鲜明对比的是，', '北狄先生一脸厌恶地看向南蛮先生。']
            reason = _ptp_config.value('text_data_f2134ab910')
            source_corresponding_segments = ['我仿佛看到了天降救星，双眼闪闪发光；', '与之形成鲜明对比的是，北狄先生一脸厌恶地看向南蛮先生。']
            item['source_aligned_width_exception'] = {'segments': source_corresponding_segments, 'widths': [metrics.width(x) for x in source_corresponding_segments], 'source_row_count': item['source_line_count'], 'reason': reason}
            item['status'] = 'source_aligned_width_extra_rows_reviewed'
        else:
            lines = [item['target_baseline']]
            reason = '完整译文实宽容纳于单行；二次逐条审阅已确认无不损害紧密语义的分行点。按用户最后的语义优先规范保留既有未换行译文，不为补足日文历史行数新增碎行。具体冲突：' + item['remaining_review_reason']
            item['status'] = 'manual_baseline_retained_semantic_unit_fits'
        assert ''.join(lines) == item['target_baseline']
        assert p.controls('\n'.join(lines)) == p.controls(item['target_baseline'])
        widths = [metrics.width(x) for x in lines]
        assert max(widths) <= item['width_limit']
        assert len(lines) <= item['height'] // item['line_height']
        item.update(target='\n'.join(lines), target_line_count=len(lines), line_widths=widths, semantic_reviewed=True, semantic_review_reason=reason, semantic_review_source=str(report_path))
        item.pop('remaining_review_reason', None)
        story_decisions.append({'location': item['location'], 'target_baseline': item['target_baseline'], 'source_line_count': item['source_line_count'], 'lines': lines, 'line_widths': widths, 'reason': reason})
    story.update(summary=dict(Counter((x['status'] for x in story['items']))), review_queue_count=0, final_context_review_input_sha256=p.sha(story_input), final_context_review_ledger=str(report_path), line_length_balance_objective=False)
    replay = p.read_json(replay_input)
    replay_before = copy.deepcopy(replay)
    review = p.read_json(AUDIT / 'replay_semantic_review_20261204_r3.json')
    assert {x['index'] for x in review['unresolved']} == set(REPLAY_LINES)
    replay_decisions = []
    for item in replay['items']:
        if item['surface'] != 'replay_summary_synopsis':
            continue
        index = int(re.search('data\\[(\\d+)\\]', item['location'])[1])
        if index not in REPLAY_LINES:
            continue
        lines = REPLAY_LINES[index]
        assert ''.join(lines) == item['target_unwrapped'], item['location']
        widths = [metrics.width(line) * 15 / 16 for line in lines]
        assert max(widths) <= 120, (index, widths)
        assert all((line and line[0] not in p.PROHIBIT_START for line in lines))
        assert p.controls('\n'.join(lines)) == p.controls(item['target_unwrapped'])
        source_indents = [re.match('^[ \\t]*', line)[0] for line in item['source'].split('\n')]
        assert source_indents[0] == '' and set(source_indents[1:]) <= {'\t' * 4}
        indents = [''] + ['\t' * 4] * (len(lines) - 1)
        item['target'] = '\n'.join((indent + line for indent, line in zip(indents, lines)))
        item['target_line_count'] = len(lines)
        replay_decisions.append({'index': index, 'location': item['location'], 'source': item['source'], 'target_baseline': item['target_unwrapped'], 'source_line_count': item['source_line_count'], 'target_line_count': len(lines), 'lines': lines, 'line_widths': widths, 'reason': REPLAY_REASONS[index], 'line_count_exception': len(lines) != item['source_line_count']})
    replay['coverage']['synopsis_line_count_mismatches'] = sum((x['source_line_count'] != x['target_line_count'] for x in replay['items'] if x['surface'] == 'replay_summary_synopsis'))
    replay['translation_policy'] += _ptp_config.value('text_data_6a94f44fd7')
    write_new(story_output, story)
    write_new(replay_output, replay)
    sread = p.read_json(story_output)
    sbase = p.read_json(story_input)
    decided = {x['location'] for x in story_decisions}
    for old, new in zip(sbase['items'], sread['items']):
        assert new['location'] == old['location']
        assert new['target'].replace('\n', '') == old['target_baseline']
        assert p.controls(new['target']) == p.controls(old['target_baseline'])
        if old['location'] not in decided:
            assert old == new
    rread = p.read_json(replay_output)
    replay_locations = {x['location'] for x in replay_decisions}
    for old, new in zip(replay_before['items'], rread['items']):
        expected = dict(old)
        if old['location'] in replay_locations:
            expected.update(target=new['target'], target_line_count=new['target_line_count'])
        assert expected == new
        if new['surface'] == 'replay_summary_synopsis':
            visual = [re.sub('^[ \\t]*', '', line) for line in new['target'].split('\n')]
            assert ''.join(visual) == old['target_unwrapped']
            assert max((metrics.width(x) * 15 / 16 for x in visual)) <= 120
    report = {'date': '2026-12-04', 'status': 'CONTEXT_REVIEW_COMPLETE_WITH_EXPLICIT_SOFT_ROW_EXCEPTIONS', 'story_input_sha256': p.sha(story_input), 'story_output': str(story_output), 'story_output_sha256': p.sha(story_output), 'story_decisions': story_decisions, 'replay_input_sha256': p.sha(replay_input), 'replay_output': str(replay_output), 'replay_output_sha256': p.sha(replay_output), 'replay_decisions': replay_decisions, 'replay_row_count_exceptions': [x['location'] for x in replay_decisions if x['line_count_exception']], 'baseline_wording_changes': 0, 'protected_control_changes': 0, 'source_record_or_page_changes': 0, 'unreviewed_records': 0, 'row_exception_policy': 'Only these exact stable selectors and baselines. The latest complete user rubric prioritizes semantics, forbids balance-only cuts and permits only soft-break changes; no page or record is added or removed.', 'known_wording_risks_unchanged': ['config/kaifukuro.json:data[20].text: 遇见了路边有位句法生硬，排版未改正文。'], 'native_height_status': 'Replay Console line pitch and tab consumer remain separately unverified; horizontal/semantic review is not runtime acceptance.', 'runtime_tested': False}
    write_new(report_path, report)
    print(json.dumps({'status': report['status'], 'story': len(story_decisions), 'replay': len(replay_decisions), 'replay_row_exceptions': len(report['replay_row_count_exceptions']), 'body_changes': 0, 'controls_changes': 0}, ensure_ascii=False))
if __name__ == '__main__':
    main()
