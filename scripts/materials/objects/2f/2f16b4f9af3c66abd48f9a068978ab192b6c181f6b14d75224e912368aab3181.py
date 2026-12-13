"""First manual context review of story phrase/ellipsis/dash line breaks."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
from pathlib import Path
import plan_story_soft_wraps_20261204 as planner
AUDIT = Path(__file__).resolve().parent
INPUT = AUDIT / 'story_soft_wrap_plan_20261204_r1.json'
OUTPUT = AUDIT / 'story_soft_wrap_plan_20261204_r3.json'
QUEUE = AUDIT / 'story_soft_wrap_review_queue_20261204_r3.json'
WRAPS = _ptp_config.value('wraps_9d4ebb5076')

def main():
    plan = planner.read_json(INPUT)
    metrics = planner.Metrics()
    by_location = {item['location']: item for item in plan['items']}
    changes = []
    for location, lines in WRAPS.items():
        item = by_location[location]
        if ''.join(lines) != item['target_baseline']:
            raise ValueError(f'Manual review altered wording: {location}')
        if len(lines) != item['source_line_count']:
            raise ValueError(f'Manual review altered source line count: {location}')
        widths = [metrics.width(line) for line in lines]
        if max(widths) > item['width_limit']:
            raise ValueError(f'Manual reviewed line exceeds native width: {location}/{widths}')
        target = '\n'.join(lines)
        if planner.controls(target) != planner.controls(item['target_baseline']):
            raise ValueError(f'Manual review altered protected controls: {location}')
        changes.append({'location': location, 'previous_status': item['status'], 'lines': lines, 'widths': widths})
        item.update({'status': 'manual_phrase_or_pause_reviewed', 'target': target, 'target_line_count': len(lines), 'line_widths': widths})
    remaining = [x for x in plan['items'] if 'needs_review' in x['status'] or 'requires_phrase' in x['status']]
    counts = planner.Counter((x['status'] for x in plan['items']))
    plan['summary'] = dict(counts)
    plan['review_queue_count'] = len(remaining)
    plan['manual_review_source_sha256'] = planner.sha(INPUT)
    plan['manual_review_records'] = changes
    OUTPUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    QUEUE.write_text(json.dumps({'source_plan_sha256': planner.sha(OUTPUT), 'count': len(remaining), 'items': remaining}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'reviewed': len(changes), 'remaining': len(remaining), 'summary': plan['summary'], 'body_changes': 0, 'output': str(OUTPUT)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
