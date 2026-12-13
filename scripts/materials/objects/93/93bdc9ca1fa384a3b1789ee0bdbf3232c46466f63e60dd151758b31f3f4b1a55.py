"""Apply only approved replay soft-wrap reviews, retaining conflict evidence."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import json
import re
from pathlib import Path
import plan_story_soft_wraps_20261204 as planner
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
INPUT = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r2.json'
REVIEW = AUDIT / 'replay_semantic_review_20261204_r3.json'
OUTPUT = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r3.json'

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    document = planner.read_json(INPUT)
    baseline = copy.deepcopy(document)
    review = planner.read_json(REVIEW)
    if review['input_sha256'] != planner.sha(INPUT):
        raise ValueError('Replay review refers to a different draft')
    by_location = {x['location']: x for x in document['items']}
    metrics = planner.Metrics(WORK / 'production_fonts_20261204_r3')
    accepted, changed, seen = ([], [], set())
    for suggestion in review['items']:
        if not suggestion.get('approved'):
            raise ValueError('Unapproved item in accepted review set')
        location = suggestion['location']
        if location in seen:
            raise ValueError('Duplicate replay review identity')
        seen.add(location)
        item = by_location[location]
        lines = suggestion['lines']
        source_lines = item['source'].split('\n')
        indents = [re.match('^[ \\t]*', line)[0] for line in source_lines]
        if suggestion['target_baseline'] != item['target_unwrapped'] or ''.join(lines) != item['target_unwrapped']:
            raise ValueError(f'Replay wording drift: {location}')
        if len(lines) != len(source_lines):
            raise ValueError(f'Replay source row count drift: {location}')
        widths = [metrics.width(line) * 15 / 16 for line in lines]
        if max(widths) > 120 + 1e-06 or any((not line or line[0] in planner.PROHIBIT_START for line in lines)):
            raise ValueError(f'Replay width or punctuation failure: {location}')
        result = '\n'.join((indent + line for indent, line in zip(indents, lines)))
        if planner.controls(result) != planner.controls(item['target']):
            raise ValueError(f'Replay controls drift: {location}')
        if result != item['target']:
            changed.append(location)
        item['target'] = result
        accepted.append({'location': location, 'line_widths': widths, 'reason': suggestion['reason']})
    pending = {x['location'] for x in review['unresolved']}
    synopsis_locations = {x['location'] for x in document['items'] if x['surface'] == 'replay_summary_synopsis'}
    if seen & pending or seen | pending != synopsis_locations:
        raise ValueError('Incomplete or ambiguous replay review coverage')
    OUTPUT.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    reread = planner.read_json(OUTPUT)
    for old, new in zip(baseline['items'], reread['items']):
        if old['location'] != new['location']:
            raise ValueError('Replay identities changed on disk')
        expected = dict(old)
        if old['location'] in seen:
            expected['target'] = by_location[old['location']]['target']
        if new != expected:
            raise ValueError('Replay non-layout fields changed on disk')
    report = {'status': 'PASS_WITH_UNRESOLVED_SEMANTIC_CONFLICTS', 'approved_synopses': len(accepted), 'changed_targets': len(changed), 'changed_locations': changed, 'pending_semantic_conflicts': len(pending), 'input_sha256': planner.sha(INPUT), 'review_sha256': planner.sha(REVIEW), 'output_sha256': planner.sha(OUTPUT), 'body_changes': 0, 'source_row_count_changes': 0, 'source_indentation_changes': 0, 'non_layout_field_changes': 0, 'readback_verified': True, 'approved': accepted, 'unresolved': review['unresolved'], 'runtime_tested': False}
    (AUDIT / 'replay_semantic_review_merge_20261204.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('approved', 'unresolved', 'changed_locations')}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
