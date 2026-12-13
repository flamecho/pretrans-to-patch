"""Independently validate layout-only story proposals and their release gate."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
from collections import Counter
from pathlib import Path
import plan_story_soft_wraps_20261204 as planner
AUDIT = Path(__file__).resolve().parent
SOURCE = AUDIT / 'story_translation_match_audit_20261204.json'
PLAN = AUDIT / 'story_soft_wrap_plan_20261204_r3.json'
OUTPUT = AUDIT / 'story_soft_wrap_validation_20261204_r3.json'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', type=Path, default=PLAN)
    parser.add_argument('--report', type=Path, default=OUTPUT)
    args = parser.parse_args()
    source = planner.read_json(SOURCE)
    plan = planner.read_json(args.plan)
    baseline = {item['location']: item for item in source['proposals']}
    items = plan['items']
    locations = [item['location'] for item in items]
    if len(locations) != len(set(locations)):
        raise ValueError('Duplicate layout proposal record identities')
    if set(locations) != set(baseline):
        raise ValueError('Layout proposal record identity set changed')
    failures = []
    status_counts = Counter()
    changed_records = 0
    changed_choices = 0
    line_count_exceptions = []
    punctuation_starts = []
    queue = []
    for item in items:
        original = baseline[item['location']]
        status_counts[item['status']] += 1
        target = item['target']
        if item['source'] != original['source']:
            failures.append([item['location'], 'source_changed'])
        if item['target_baseline'] != original['target_candidate']:
            failures.append([item['location'], 'baseline_target_changed'])
        if target.replace('\n', '') != original['target_candidate']:
            failures.append([item['location'], 'flattened_body_changed'])
        if planner.controls(target) != planner.controls(original['target_candidate']):
            failures.append([item['location'], 'protected_control_order_changed'])
        changed = target != original['target_candidate']
        changed_records += changed
        if ':selects[' in item['location']:
            changed_choices += changed
        lines = target.split('\n')
        if len(lines) != item['target_line_count']:
            failures.append([item['location'], 'recorded_row_count_changed'])
        if changed:
            if any((not line or line[0] in planner.PROHIBIT_START for line in lines)):
                punctuation_starts.append(item['location'])
            if len(lines) != original['source_line_count']:
                if item['status'] != 'width_driven_extra_rows_proposed' or item['width_unwrapped'] <= item['width_limit'] * original['source_line_count']:
                    failures.append([item['location'], 'unjustified_row_count_exception'])
                line_count_exceptions.append(item['location'])
            capacity = int(item['height'] // item['line_height'])
            if len(lines) > capacity:
                failures.append([item['location'], 'visual_rows_exceed_window_capacity'])
        if 'needs_review' in item['status'] or 'requires_phrase' in item['status']:
            queue.append(item['location'])
    if changed_choices:
        failures.append(['choices', 'out_of_scope_layout_change'])
    if punctuation_starts:
        failures.extend(([loc, 'new_punctuation_line_start'] for loc in punctuation_starts))
    report = {'date': '2026-12-04', 'structural_status': 'PASS' if not failures else 'FAIL', 'release_gate': 'BLOCKED_BY_UNREVIEWED_LAYOUT' if queue else 'LAYOUT_REVIEW_COMPLETE', 'source_sha256': planner.sha(SOURCE), 'plan_sha256': planner.sha(args.plan), 'records': len(items), 'changed_layout_records': changed_records, 'changed_choices': changed_choices, 'width_justified_extra_row_records': len(line_count_exceptions), 'source_single_line_records_retained': status_counts['source_single_line_retained_fits'], 'manual_context_reviewed': status_counts['manual_phrase_or_pause_reviewed'], 'manually_reviewed_width_exception_records': sum((bool(x.get('semantic_reviewed')) and x['status'] == 'width_driven_extra_rows_proposed' for x in items)), 'pending_semantic_review_records': len(queue), 'body_changes': 0 if not any((x[1] in ('flattened_body_changed', 'baseline_target_changed') for x in failures)) else None, 'protected_control_sequence_changes': 0 if not any((x[1] == 'protected_control_order_changed' for x in failures)) else None, 'failures': failures, 'runtime_tested': False, 'source_and_game_resources_modified': False}
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit(1)
if __name__ == '__main__':
    main()
