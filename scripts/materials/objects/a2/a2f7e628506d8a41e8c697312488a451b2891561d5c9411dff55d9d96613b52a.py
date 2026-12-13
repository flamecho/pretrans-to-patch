"""Manually read phrase/pause cuts for queue entries 650–1038.

The strings below are editorial choices, not outputs of a splitter. Exact
baseline and control checks guard the transfer into the independent ledger.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import json
import re
import sys
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
sys.path.insert(0, str(AUDIT))
import plan_story_soft_wraps_20261204 as planner
CUTS = _ptp_config.value('cuts_da191e8eb7')
UNRESOLVED = _ptp_config.value('unresolved_7adb09161a')

def main():
    queue_path = AUDIT / 'story_soft_wrap_review_queue_20261204_r3.json'
    queue = planner.read_json(queue_path)
    metrics = planner.Metrics()
    items, unresolved = ([], [])
    for index in range(650, 1039):
        item = queue['items'][index]
        if index not in CUTS:
            unresolved.append({'queue_index': index, 'location': item['location'], 'target_baseline': item['target_baseline'], 'reason': UNRESOLVED.get(index, '尚未完成本轮人工审阅。')})
            continue
        lines = CUTS[index].split('|')
        assert ''.join(lines) == item['target_baseline'], (index, 'baseline mismatch')
        assert len(lines) == item['source_line_count'], (index, 'line count mismatch')
        assert planner.controls('\n'.join(lines)) == planner.controls(item['target_baseline']), (index, 'control mismatch')
        widths = [metrics.width(s) for s in lines]
        forbidden = [s for s in lines[1:] if s[0] in planner.PROHIBIT_START]
        assert not forbidden, (index, 'leading punctuation')
        if max(widths) > item['width_limit']:
            unresolved.append({'queue_index': index, 'location': item['location'], 'target_baseline': item['target_baseline'], 'proposed_lines': lines, 'widths': widths, 'reason': '语义断点已读，但当前宽度模型超宽，不能自动准入。'})
            continue
        boundaries = [lines[i][-1] for i in range(len(lines) - 1)]
        reason = '按完整语句审阅；优先保留句号、逗号等分句边界。' if all((c in planner.SENTENCE | planner.CLAUSE | planner.OTHER | planner.CLOSE for c in boundaries)) else '按完整语句审阅；停顿或自然短语边界用于保留源行数，未按行长均衡切分；姓名、词语及控制串保持完整。'
        items.append({'queue_index': index, 'location': item['location'], 'source': item['source'], 'source_line_count': item['source_line_count'], 'target_baseline': item['target_baseline'], 'lines': lines, 'reason': reason, 'old_model_widths': widths})
    report = {'scope': 'story r3 review queue indices 650 through 1038 inclusive', 'source_queue_sha256': planner.sha(queue_path), 'reviewed_accepted': len(items), 'unresolved_count': len(unresolved), 'items': items, 'unresolved': unresolved, 'body_changes': 0, 'protected_control_sequence_changes': 0, 'font_metric_revalidation_required': True, 'runtime_tested': False}
    output = AUDIT / 'story_wrap_agent_review_20261204_tail.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'accepted': len(items), 'unresolved': len(unresolved), 'output': str(output)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
