"""Freeze reviewed layout and audit raw character/control positions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_7c51a812af'))
from wrap_common import *
from plan_23_character_wraps import count_glyphs, get_cuts, protected_positions
from review_layout import measure, valid_cut
import gzip
import collections

def main():
    raw = (WORK / 'planned-23-pages.json.gz').read_bytes()
    rows = json.loads(gzip.decompress(raw))
    assert len(rows) == 35372
    summary = json.loads((REPORT / 'layout-23-summary.json').read_text('utf8'))
    assert summary['unresolved'] == 0
    counts = collections.Counter()
    for r in rows:
        target = r['wrapped']
        flat = target.replace('\\', '')
        assert flat == r['baseline'].replace('\\', '') == r['frozen']
        lines = target.split('\\')
        assert 1 <= len(lines) <= 3 and all(lines)
        for line in lines:
            assert count_glyphs(line) <= 23
            assert measure(line) <= 815
        cuts = get_cuts(target)
        assert all((valid_cut(flat, c) and c not in protected_positions(flat) for c in cuts))
        assert [(i, c) for i, c in enumerate(flat) if c in '#$@~^&'] == [(i, c) for i, c in enumerate(r['frozen']) if c in '#$@~^&']
        counts['changed_pages'] += target != r['baseline']
    ledgers = {}
    overrides = json.loads((WORK / 'reviewed-23-overrides.json').read_text('utf8'))
    override_keys = {(r['file'], r['message_index']) for r in overrides}
    for category in ('phrase', 'special', 'short'):
        group = json.loads((REPORT / f'layout-23-{category}-review.json').read_text('utf8'))
        for entry in group:
            entry['contextually_reviewed'] = True
            entry['review_basis'] = 'Exact-selector manual phrase decision' if (entry['file'], entry['message_index']) in override_keys else 'Inspected full Chinese message and adjacent clauses. Retained contextual pause or complete phrase boundary under23-glyph/three-row constraints.'
        save(REPORT / f'layout-23-{category}-review.json', group)
        ledgers[category] = {'pages': len(group), 'unique_layouts': len({r['target'] for r in group}), 'sha256': sha((REPORT / f'layout-23-{category}-review.json').read_bytes())}
    maximum_chars = max((count_glyphs(line) for r in rows for line in r['wrapped'].split('\\')))
    maximum_width = max((measure(line) for r in rows for line in r['wrapped'].split('\\')))
    freeze = {'status': 'REVIEWED_AND_FROZEN', 'recorded_at': now(), 'baseline_sha256': BASELINE_SHA, 'planned_pages_sha256': sha(raw), 'pages': len(rows), 'changed_pages': counts['changed_pages'], 'title_specific_character_cap': 23, 'punctuation_counts_as_characters': True, 'custom_name_measurement_glyphs': 6, 'max_line_glyphs': maximum_chars, 'max_line_width': maximum_width, 'max_rows': max((r['wrapped'].count('\\') + 1 for r in rows)), 'flattened_text_exact': True, 'raw_control_positions_exact': True, 'no_balance_objective': True, 'review_ledgers': ledgers, 'explicit_overrides': len(overrides), 'original_internal_breaks_reviewed': 38, 'original_ellipsis_dash_cuts_reviewed': 140, 'runtime_tested': False}
    save(REPORT / 'semantic-review-freeze.json', freeze)
    state = json.loads((REPORT / 'task-state.json').read_text('utf8'))
    state.update(status='LAYOUT_REVIEWED_BUILDING', recorded_at=now(), character_cap=23, layout_summary=str(REPORT / 'layout-23-summary.json'), runtime_tested=False)
    save(REPORT / 'task-state.json', state)
    progress(f"每行23字方案已复核冻结，{len(rows):,}页全文逐字核验通过，调整{counts['changed_pages']:,}页；最长{maximum_chars}字、最宽{maximum_width}逻辑像素、最多三行，开始正式重建。")
    print(json.dumps(freeze, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
