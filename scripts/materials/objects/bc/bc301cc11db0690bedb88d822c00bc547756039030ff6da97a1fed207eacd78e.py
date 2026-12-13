"""Manual complete-message review of queue rows 0..299; never rewrites prose."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
sys.path.insert(0, str(AUDIT))
import plan_story_soft_wraps_20261204 as planner
INPUT = AUDIT / 'story_soft_wrap_review_queue_20261204_r3.json'
OUTPUT = AUDIT / 'story_wrap_agent_review_20261204_batch1.json'
REVIEWED = _ptp_config.value('reviewed_47af37d63a')
UNRESOLVED_REASONS = _ptp_config.value('unresolved_reasons_4c3848dbc9')

def main():
    document = planner.read_json(INPUT)
    queue = document['items'][:300]
    if set(REVIEWED) | set(UNRESOLVED_REASONS) != set(range(300)):
        missing = set(range(300)) - set(REVIEWED) - set(UNRESOLVED_REASONS)
        raise ValueError(f'Missing manual disposition: {sorted(missing)}')
    if set(REVIEWED) & set(UNRESOLVED_REASONS):
        raise ValueError('Conflicting manual dispositions')
    metrics = planner.Metrics()
    accepted = []
    unresolved = []
    for index, item in enumerate(queue):
        common = {'queue_index': index, 'location': item['location'], 'source': item['source'], 'target_baseline': item['target_baseline'], 'source_line_count': item['source_line_count'], 'width_limit': item['width_limit']}
        if index not in REVIEWED:
            unresolved.append({**common, 'reason': UNRESOLVED_REASONS[index]})
            continue
        proposed, reason = REVIEWED[index]
        lines = proposed.split('|')
        if ''.join(lines) != item['target_baseline']:
            raise ValueError(f"Body changed: {index}/{item['location']}")
        if len(lines) != item['source_line_count']:
            raise ValueError(f'Original line count changed: {index}')
        if planner.controls('\n'.join(lines)) != planner.controls(item['target_baseline']):
            raise ValueError(f'Control order changed: {index}')
        if any((not x or x[0] in planner.PROHIBIT_START for x in lines)):
            raise ValueError(f'Forbidden line start: {index}')
        widths = [metrics.width(x) for x in lines]
        if max(widths) > item['width_limit'] + 1e-06:
            raise ValueError(f'Width exceeded: {index}/{widths}')
        accepted.append({**common, 'lines': lines, 'line_widths': widths, 'reason': reason})
    output = {'status': 'MANUAL_PROPOSALS_NOT_APPLIED', 'generated': '2026-12-04', 'reviewed_queue_range': [0, 299], 'queue_sha256': hashlib.sha256(INPUT.read_bytes()).hexdigest(), 'complete_messages_read': len(queue), 'accepted_proposal_count': len(accepted), 'unresolved_count': len(unresolved), 'metrics_basis': 'Current r3 planner: maximum assigned advance across six faces; must recheck against repaired final proportional glyph metrics.', 'body_changes': 0, 'protected_control_sequence_changes': 0, 'original_source_line_count_changes': 0, 'line_length_balance_objective': False, 'runtime_tested': False, 'items': accepted, 'unresolved': unresolved}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in output.items() if k not in ('items', 'unresolved')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
