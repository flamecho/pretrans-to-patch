"""Resolve remaining story line breaks against the final rebuilt fonts."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import copy
import hashlib
import json
from pathlib import Path
import reflow_feedback_story_20261204 as reflow
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
FONT_ROOT = WORK / 'production_fonts_20261204_r10'
INPUT = AUDIT / 'story_soft_wrap_plan_20261205_r10.json'
INPUT_REPORT = AUDIT / 'story_soft_wrap_feedback_validation_20261205_r10.json'
OUTPUT = AUDIT / 'story_soft_wrap_plan_20261205_r11.json'
REPORT = AUDIT / 'story_pending_semantic_review_20261205_r1.json'
DECISIONS = _ptp_config.value('decisions_e71f4ddb96')

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main() -> None:
    assert not OUTPUT.exists() and (not REPORT.exists())
    plan = json.loads(INPUT.read_text(encoding='utf-8-sig'))
    source_report = json.loads(INPUT_REPORT.read_text(encoding='utf-8-sig'))
    pending = {x['location']: x for x in source_report['pending']}
    assert set(pending) == set(DECISIONS)
    metrics = reflow.Metrics(FONT_ROOT)
    old = copy.deepcopy(plan)
    reasons = {}
    for item in plan['items']:
        location = item['location']
        if location not in DECISIONS:
            continue
        source = pending[location]
        lines, reason = DECISIONS[location]
        flat = source['text'].replace('\n', '')
        assert ''.join(lines) == flat, location
        assert 1 <= len(lines) <= source['max_rows'], (location, len(lines), source['max_rows'])
        assert all((line and line[0] not in reflow.FORBID for line in lines)), location
        widths = [metrics.width(line) for line in lines]
        assert max(widths) <= source['limit'], (location, widths, source['limit'])
        item.update(target='\n'.join(lines), target_line_count=len(lines), line_widths=widths, width_unwrapped=metrics.width(flat), status='manual_semantic_wrap_reviewed', semantic_reviewed=True, semantic_review_reason=reason, semantic_review_font_root=str(FONT_ROOT))
        reasons[location] = {'source': source['source'], 'target_baseline': flat, 'lines': lines, 'line_widths': widths, 'width_limit': source['limit'], 'max_rows': source['max_rows'], 'reason': reason}
    assert len(reasons) == len(DECISIONS)
    plan['status'] = 'PASS'
    plan['review_queue_count'] = 0
    plan['semantic_review_ledger'] = str(REPORT)
    OUTPUT.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    reread = json.loads(OUTPUT.read_text(encoding='utf-8-sig'))
    assert len(reread['items']) == len(old['items']) == 30504
    by_old = {x['location']: x for x in old['items']}
    for item in reread['items']:
        previous = by_old[item['location']]
        assert item['target'].replace('\n', '') == previous['target_baseline']
        assert reflow.p.TOKEN.findall(item['target'].replace('\n', '')) == reflow.p.TOKEN.findall(previous['target_baseline'])
        if item['location'] not in DECISIONS:
            assert item == previous
    report = {'status': 'PASS', 'input_plan_sha256': sha(INPUT), 'output_plan': str(OUTPUT), 'output_plan_sha256': sha(OUTPUT), 'final_font_root': str(FONT_ROOT), 'pending_items_reviewed': len(reasons), 'wording_changes': 0, 'control_sequence_changes': 0, 'record_or_page_boundary_changes': 0, 'runtime_tested': False, 'decisions': reasons}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    plan = json.loads(OUTPUT.read_text(encoding='utf-8-sig'))
    print(json.dumps({'status': 'PASS', 'items': len(reasons), 'plan': str(OUTPUT), 'plan_sha256': sha(OUTPUT), 'ledger': str(REPORT), 'ledger_sha256': sha(REPORT)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
