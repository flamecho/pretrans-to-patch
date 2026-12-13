"""Human-authored semantic cuts, review queue indices 300..649 only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import plan_story_soft_wraps_20261204 as planner
CUTS = _ptp_config.value('cuts_c76cbc0249')
UNRESOLVED = _ptp_config.value('unresolved_32aa83cc7f')
ALIASES = {500: 482, 501: 483, 502: 484, 503: 485, 504: 486, 505: 487, 506: 488, 507: 489, 508: 481, 509: 482, 510: 483, 511: 484, 512: 485, 513: 486, 514: 487, 515: 488, 516: 489}

def main():
    path = ROOT / 'story_soft_wrap_review_queue_20261204_r3.json'
    raw = path.read_bytes()
    queue = json.loads(raw)
    for index, reference in ALIASES.items():
        a, b = (queue['items'][index], queue['items'][reference])
        assert (a['source'], a['target_baseline'], a['source_line_count']) == (b['source'], b['target_baseline'], b['source_line_count']), (index, reference)
        if reference in CUTS:
            CUTS[index] = CUTS[reference]
        else:
            UNRESOLVED[index] = UNRESOLVED[reference]
    metrics = planner.Metrics()
    items = []
    rejected = []
    for index, authored in sorted(CUTS.items()):
        q = queue['items'][index]
        lines = authored.split('/')
        assert ''.join(lines) == q['target_baseline'], (index, q['target_baseline'], lines)
        if len(lines) != q['source_line_count']:
            assert len(lines) > q['source_line_count'] and metrics.width(q['target_baseline']) > q['source_line_count'] * q['width_limit'], (index, len(lines), q['source_line_count'])
            assert len(lines) <= q['height'] / q['line_height'], index
        assert planner.controls('\n'.join(lines)) == planner.controls(q['target_baseline']), index
        assert all((line and (not line[0].isspace()) and (line[0] not in planner.PROHIBIT_START) for line in lines)), index
        widths = [metrics.width(line) for line in lines]
        if max(widths) > q['width_limit'] + 1e-06:
            rejected.append({'index': index, 'location': q['location'], 'lines': lines, 'widths': widths})
            continue
        pause = any((line.endswith(('……', '——', '――', '──')) for line in lines[:-1]))
        reason = '逐条对照整句及日文行数，优先现有句号/逗号；其余按完整主语、时间状语或自然短语边界分行，仅为原行数约束，不平衡行长。'
        if pause:
            reason += '省略号或破折号在此承担语气停顿，整体保留后换行。'
        if len(lines) > q['source_line_count']:
            reason += '无换行正文实测超出原行数容量，故按原生窗口宽度增加视觉行，不增翻页。'
        if index == 521:
            reason += '末行哈哈是完整笑声，原句省略号后转笑，非为均衡截短。'
        if index in (632, 641):
            reason += '末行是原文显式末行对应的完整动作谓语；长短不齐保留。'
        if index == 392:
            reason += '只在原标点处分成两行会有448px长行；首行保留完整主语这个谜团，再接次行谓语，贰号寮名词结构不拆。'
        if index == 553:
            reason += '十种神宝之一为完整称谓，下一行保留完整同位专名「沖津镜」并接力量说明；后续句子并在末行，避免拆开专名或行首省略号。'
        if index == 590:
            reason += '原日文三行的宣布句采用时间、完整动作谓语、完整引号专名三行，活动名及～！」不拆；两条短行是原行数约束，不平衡长度。'
        items.append({'queue_index': index, 'location': q['location'], 'target_baseline': q['target_baseline'], 'lines': lines, 'reason': reason, 'source_line_count': q['source_line_count'], 'target_line_count': len(lines), 'width_driven_extra_rows': len(lines) > q['source_line_count'], 'review_category': 'manual_width_driven_extra_rows_reviewed' if len(lines) > q['source_line_count'] else 'manual_phrase_or_pause_reviewed', 'width_limit': q['width_limit'], 'current_model_widths': widths})
    unresolved = [{'queue_index': i, 'location': queue['items'][i]['location'], 'target_baseline': queue['items'][i]['target_baseline'], 'reason': reason} for i, reason in sorted(UNRESOLVED.items())]
    for r in rejected:
        unresolved.append({**r, 'queue_index': r['index'], 'reason': '语义方案仍超过原生窗口；不能仅为均衡行长重切，待进一步整体审阅。'})
    report = {'source_queue_sha256': hashlib.sha256(raw).hexdigest(), 'scope': [300, 649], 'reviewed_indices': sorted(set(CUTS) | set(UNRESOLVED)), 'reviewed_count': len(CUTS) + len(UNRESOLVED), 'accepted_count': len(items), 'unresolved_count': len(unresolved), 'items': items, 'unresolved': unresolved, 'actual_final_font_remeasure_required': True}
    assert report['reviewed_indices'] == list(range(300, 650)), 'Every assigned record must be explicitly reviewed.'
    assert not set(CUTS) & set(UNRESOLVED), 'A record cannot be both accepted and unresolved.'
    out = ROOT / 'story_wrap_agent_review_20261204_middle.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'accepted': len(items), 'unresolved': len(unresolved), 'rejected_widths': rejected}, ensure_ascii=False))
if __name__ == '__main__':
    main()
