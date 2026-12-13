"""Individually reviewed remaining 139 story-layout conflicts, final r3 metrics."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
sys.path.insert(0, str(AUDIT))
import plan_story_soft_wraps_20261204 as planner
INPUT = AUDIT / 'story_soft_wrap_review_queue_20261204_r4.json'
OUTPUT = AUDIT / 'story_wrap_conflict_second_review_20261204.json'
FONTS = WORK / 'production_fonts_20261204_r3'
CUTS = _ptp_config.value('cuts_394ded33f7')
UNRESOLVED = _ptp_config.value('unresolved_7836461ca1')

def main():
    raw = INPUT.read_bytes()
    queue = json.loads(raw)
    assert len(queue['items']) == 139
    assert set(CUTS) | set(UNRESOLVED) == set(range(139))
    assert not set(CUTS) & set(UNRESOLVED)
    metrics = planner.Metrics(FONTS)
    accepted = []
    for index, (authored, reason) in sorted(CUTS.items()):
        q = queue['items'][index]
        lines = authored.split('/')
        assert ''.join(lines) == q['target_baseline'], (index, q['target_baseline'], lines)
        assert len(lines) == q['source_line_count'], (index, len(lines), q['source_line_count'])
        assert planner.controls('\n'.join(lines)) == planner.controls(q['target_baseline']), index
        assert all((line and (not line[0].isspace()) and (line[0] not in planner.PROHIBIT_START) for line in lines)), index
        widths = [metrics.width(line) for line in lines]
        assert max(widths) <= q['width_limit'] + 1e-06, (index, widths, lines)
        assert len(lines) <= q['height'] / q['line_height'], index
        accepted.append({'queue_index': index, 'location': q['location'], 'target_baseline': q['target_baseline'], 'lines': lines, 'reason': reason, 'source_line_count': q['source_line_count'], 'target_line_count': len(lines), 'width_limit': q['width_limit'], 'actual_font_line_widths': widths, 'width_driven_extra_rows': False, 'review_category': 'manual_phrase_or_pause_reviewed', 'previous_status': q['status']})
    unresolved = [{'queue_index': i, 'location': queue['items'][i]['location'], 'target_baseline': queue['items'][i]['target_baseline'], 'reason': reason, 'source_line_count': queue['items'][i]['source_line_count'], 'previous_status': queue['items'][i]['status']} for i, reason in sorted(UNRESOLVED.items())]
    report = {'source_queue_sha256': hashlib.sha256(raw).hexdigest(), 'scope': [0, 138], 'font_root': str(FONTS), 'reviewed_count': 139, 'accepted_count': len(accepted), 'unresolved_count': len(unresolved), 'body_changes': 0, 'control_changes': 0, 'source_row_count_changes': 0, 'width_driven_extra_rows': 0, 'reviewed_indices': list(range(139)), 'items': accepted, 'unresolved': unresolved, 'runtime_tested': False}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'reviewed': 139, 'accepted': len(accepted), 'unresolved': len(unresolved), 'output_sha256': hashlib.sha256(OUTPUT.read_bytes()).hexdigest()}, ensure_ascii=False))
if __name__ == '__main__':
    main()
