"""Independent manual review of all 134 replay synopses, with frozen prose."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
import sys
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
sys.path.insert(0, str(AUDIT))
import plan_story_soft_wraps_20261204 as planner
INPUT = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r2.json'
OUTPUT = AUDIT / 'replay_semantic_review_20261204_r3.json'
FONT_ROOT = WORK / 'production_fonts_20261204_r3'
REVISED = _ptp_config.value('revised_77d04db541')
RETAINED = _ptp_config.value('retained_5f741c972a')
UNRESOLVED = _ptp_config.value('unresolved_0f88621e02')

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    supplied = planner.read_json(INPUT)
    items = [x for x in supplied['items'] if x['surface'] == 'replay_summary_synopsis']
    by_index = {int(re.search('data\\[(\\d+)\\]', x['location'])[1]): x for x in items}
    if set(by_index) != set(range(134)):
        raise ValueError('Replay identity set differs from 0..133')
    disposition_sets = [set(REVISED), set(RETAINED), set(UNRESOLVED)]
    if set.union(*disposition_sets) != set(by_index) or sum(map(len, disposition_sets)) != len(items):
        raise ValueError('Every replay requires exactly one manual disposition')
    metrics = planner.Metrics(FONT_ROOT)
    approved = []
    unresolved = []
    for index in range(134):
        item = by_index[index]
        source_lines = item['source'].split('\n')
        indents = [re.match('^[ \\t]*', line)[0] for line in source_lines]
        previous = item['target'].split('\n')
        if len(previous) != len(source_lines):
            raise ValueError(f'Input line-count mismatch: {index}')
        if any((not line.startswith(indent) for line, indent in zip(previous, indents))):
            raise ValueError(f'Input structural indentation mismatch: {index}')
        prior_lines = [line[len(indent):] for line, indent in zip(previous, indents)]
        baseline = ''.join(prior_lines)
        if baseline != item['target_unwrapped']:
            raise ValueError(f'Input flattened target differs from frozen wording: {index}')
        record = {'index': index, 'location': item['location'], 'source': item['source'], 'target_baseline': baseline, 'source_line_count': len(source_lines), 'structural_indents': indents, 'previous_lines': prior_lines}
        if index in UNRESOLVED:
            unresolved.append({**record, 'status': 'UNRESOLVED_NOT_APPROVED', 'lines': prior_lines, 'reason': UNRESOLVED[index], 'line_widths': [metrics.width(line) * 15 / 16 for line in prior_lines], 'approved': False})
            continue
        if index in REVISED:
            candidate, reason = REVISED[index]
            lines = candidate.split('|')
        else:
            reason = RETAINED[index]
            lines = prior_lines
        if ''.join(lines) != baseline:
            raise ValueError(f'Manual body change: {index}')
        if len(lines) != len(source_lines):
            raise ValueError(f'Manual source line-count change: {index}')
        if planner.controls('\n'.join(lines)) != planner.controls(baseline):
            raise ValueError(f'Manual controls changed: {index}')
        if any((not line or line.isspace() or line[0] in planner.PROHIBIT_START for line in lines)):
            raise ValueError(f'Blank or forbidden line start: {index}')
        widths = [metrics.width(line) * 15 / 16 for line in lines]
        if max(widths) > 120 + 1e-06:
            raise ValueError(f'Native-metric replay overflow: {index}/{widths}')
        if any((re.fullmatch('[\\W_]+', line) for line in lines)):
            raise ValueError(f'Punctuation-only approved line: {index}')
        target = '\n'.join((indent + line for indent, line in zip(indents, lines)))
        readback = target.split('\n')
        if ''.join((line[len(indent):] for line, indent in zip(readback, indents))) != baseline:
            raise ValueError(f'Reconstructed body mismatch: {index}')
        approved.append({**record, 'status': 'MANUALLY_REVISED' if lines != prior_lines else 'MANUALLY_RETAINED', 'lines': lines, 'target': target, 'line_widths': widths, 'reason': reason, 'approved': True})
    output = {'status': 'MANUAL_REVIEW_WITH_EXPLICIT_UNRESOLVED_CONFLICTS', 'generated': '2026-12-04', 'input_sha256': sha(INPUT), 'complete_synopses_read': 134, 'approved_count': len(approved), 'changed_count': sum((x['status'] == 'MANUALLY_REVISED' for x in approved)), 'retained_count': sum((x['status'] == 'MANUALLY_RETAINED' for x in approved)), 'unresolved_count': len(unresolved), 'metrics_root': str(FONT_ROOT), 'width': 120, 'font_size': 15, 'metrics_scale': '15/16 of maximum actual compiled 16px advances across six selected faces', 'metric_json_sha256': {f'textfont{slot}_16_0': sha(FONT_ROOT / f'textfont{slot}_16_0/readback/textfont{slot}_16_0.json') for slot in range(6)}, 'body_changes': 0, 'source_line_count_changes': 0, 'source_structural_indentation_changes': 0, 'protected_control_sequence_changes': 0, 'line_length_balance_objective': False, 'existing_proposals_modified': False, 'runtime_tested': False, 'unresolved_policy': 'The lines in unresolved entries are original context only and MUST NOT be treated as approved or applied as reviewed layouts.', 'items': approved, 'unresolved': unresolved}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in output.items() if k not in ('items', 'unresolved', 'metric_json_sha256')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
