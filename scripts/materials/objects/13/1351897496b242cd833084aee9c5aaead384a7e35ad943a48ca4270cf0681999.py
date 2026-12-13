"""Apply exact manual proposals and remeasure every row with compiled fonts."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
from collections import Counter
from pathlib import Path
import plan_story_soft_wraps_20261204 as planner
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
INPUT = AUDIT / 'story_soft_wrap_plan_20261204_r3.json'
OUTPUT = AUDIT / 'story_soft_wrap_plan_20261204_r4.json'
QUEUE = AUDIT / 'story_soft_wrap_review_queue_20261204_r4.json'
SOURCES = [AUDIT / f'story_wrap_agent_review_20261204_{name}.json' for name in ('batch1', 'middle', 'tail')]

def main():
    global INPUT, OUTPUT, QUEUE, SOURCES
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=INPUT)
    parser.add_argument('--input-queue', type=Path, default=AUDIT / 'story_soft_wrap_review_queue_20261204_r3.json')
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--output-queue', type=Path, default=QUEUE)
    parser.add_argument('--review', type=Path, action='append')
    parser.add_argument('--report', type=Path, default=AUDIT / 'story_semantic_review_merge_20261204.json')
    args = parser.parse_args()
    INPUT, OUTPUT, QUEUE = (args.input, args.output, args.output_queue)
    if args.review:
        SOURCES = args.review
    if OUTPUT.exists() or QUEUE.exists():
        raise FileExistsError('Preserve prior manual review output')
    plan = planner.read_json(INPUT)
    original_queue = planner.read_json(args.input_queue)
    queued = {x['location'] for x in original_queue['items']}
    by_location = {x['location']: x for x in plan['items']}
    metrics = planner.Metrics(WORK / 'production_fonts_20261204_r3')
    seen, accepted, rejected, unresolved = (set(), [], [], {})
    for source in SOURCES:
        review = planner.read_json(source)
        for item in review.get('unresolved', []):
            location = item['location']
            if location in seen or location not in queued:
                raise ValueError(f'Duplicate or unqueued review: {location}')
            seen.add(location)
            unresolved[location] = item['reason']
        for suggestion in review['items']:
            location = suggestion['location']
            if location in seen or location not in queued:
                raise ValueError(f'Duplicate or unqueued proposal: {location}')
            seen.add(location)
            item = by_location[location]
            lines = suggestion['lines']
            baseline = item['target_baseline']
            if suggestion['target_baseline'] != baseline or ''.join(lines) != baseline:
                raise ValueError(f'Manual proposal changes wording: {location}')
            if not lines or any((not line or line[0] in planner.PROHIBIT_START for line in lines)):
                raise ValueError(f'Empty row or punctuation start: {location}')
            target = '\n'.join(lines)
            if planner.controls(target) != planner.controls(baseline):
                raise ValueError(f'Protected controls changed: {location}')
            source_rows = item['source_line_count']
            widths = [metrics.width(x) for x in lines]
            capacity = int(item['height'] // item['line_height'])
            extra = len(lines) != source_rows
            if extra and (not (len(lines) > source_rows and metrics.width(baseline) > item['width_limit'] * source_rows)):
                raise ValueError(f'Extra rows lack actual-width evidence: {location}')
            if len(lines) > capacity or max(widths) > item['width_limit'] + 1e-06:
                rejected.append({'location': location, 'reason': 'Final compiled metrics exceed row width/capacity', 'lines': lines, 'actual_widths': widths})
                unresolved[location] = rejected[-1]['reason']
                continue
            item.update({'target': target, 'target_line_count': len(lines), 'line_widths': widths, 'status': 'width_driven_extra_rows_proposed' if extra else 'manual_phrase_or_pause_reviewed', 'semantic_reviewed': True, 'semantic_review_reason': suggestion['reason'], 'semantic_review_source': str(source)})
            accepted.append({'location': location, 'source': str(source), 'extra_rows': extra, 'lines': lines, 'actual_widths': widths})
    if seen != queued:
        raise ValueError(f'Review set is incomplete: {len(queued - seen)} missing')
    width_conflicts = []
    for item in plan['items']:
        if 'width_limit' not in item:
            continue
        item['width_unwrapped'] = metrics.width(item['target_baseline'])
        item['line_widths'] = [metrics.width(x) for x in item['target'].split('\n')]
        if 'needs_review' not in item['status'] and 'requires_phrase' not in item['status'] and (max(item['line_widths']) > item['width_limit'] + 1e-06):
            width_conflicts.append(item['location'])
            item['status'] = 'final_compiled_width_needs_review'
            unresolved[item['location']] = 'Final compiled width exceeds measured window'
        if item['location'] in unresolved:
            item['semantic_review_attempted'] = True
            item['remaining_review_reason'] = unresolved[item['location']]
    remaining = [x for x in plan['items'] if 'needs_review' in x['status'] or 'requires_phrase' in x['status']]
    plan.update({'summary': dict(Counter((x['status'] for x in plan['items']))), 'review_queue_count': len(remaining), 'metrics_basis': 'Actual independently compiled production_fonts_20261204_r3; default dynamic name 彩雪; maximum across six fonts', 'semantic_review_merge_source_sha256': planner.sha(INPUT), 'semantic_review_merge_inputs': [{'path': str(p), 'sha256': planner.sha(p)} for p in SOURCES], 'semantic_review_merge_accepted': len(accepted), 'semantic_review_merge_rejected': rejected, 'semantic_review_merge_records': accepted, 'line_length_balance_objective': False})
    OUTPUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    QUEUE.write_text(json.dumps({'source_plan_sha256': planner.sha(OUTPUT), 'count': len(remaining), 'items': remaining}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'status': 'STRUCTURAL_PASS_PENDING_CONFLICT_RESOLUTION', 'accepted': len(accepted), 'rejected_on_final_width': rejected, 'new_width_conflicts': width_conflicts, 'pending': len(remaining), 'body_changes': 0, 'protected_control_changes': 0, 'output_sha256': planner.sha(OUTPUT), 'summary': plan['summary'], 'runtime_tested': False}
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
