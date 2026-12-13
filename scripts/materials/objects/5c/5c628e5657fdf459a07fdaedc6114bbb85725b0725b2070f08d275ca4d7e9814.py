"""Optional semantic reflow from the separately frozen content-repair baseline.

No Japanese row quota and no line-length balance objective. Existing reviewed
phrase boundaries are used only if punctuation alone cannot satisfy width.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import difflib
import hashlib
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
import plan_story_soft_wraps_20261204 as p
W = Path(__file__).resolve().parents[1]
A = W / 'audit'
INPUT = A / 'story_content_repaired_frozen_20261204_r7.json'
TOKEN = p.TOKEN
SENT = set('。！？!?')
CLAUSE = set('，,；;')
OTHER = set('：:、')
PAUSE = set('…—―─')
CLOSE = p.CLOSE
OPEN = set('「『“‘（(【《〈〔')
FORBID = p.PROHIBIT_START | set('…—―─')

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, value):
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')

class Metrics:

    def __init__(self, root):
        self.root = Path(root)
        self.codes = [read(self.root / f'textfont{s}_16_0/readback/textfont{s}_16_0.json')['code'] for s in range(6)]
        self.provisional = self.root.name == 'production_fonts_20261204_r6'

    @lru_cache(maxsize=131072)
    def width(self, text):
        visible = TOKEN.sub('', text.replace('$cf.playerName;', '彩雪'))

        def advance(c, code):
            if c == '\t':
                return 0.0
            if self.provisional and c in '…―─—':
                return 16.0
            return float(code[c]['width'])
        return max((sum((advance(c, code) for c in visible)) for code in self.codes))

def existing_cuts(old, new):
    flat = old.replace('\n', '')
    oldcuts = []
    n = 0
    for line in old.split('\n')[:-1]:
        n += len(line)
        oldcuts.append(n)
    mapped = {}
    for tag, i, j, a, b in difflib.SequenceMatcher(a=flat, b=new, autojunk=False).get_opcodes():
        if tag == 'equal':
            for cut in oldcuts:
                if i <= cut <= j:
                    mapped[cut] = a + cut - i
    return {mapped[c] for c in oldcuts if c in mapped and 0 < mapped[c] < len(new)}

def tier_at(text, offset):
    left = text[:offset].rstrip(''.join(CLOSE))
    if not left:
        return None
    c = left[-1]
    return 0 if c in SENT else 1 if c in CLAUSE else 2 if c in OTHER else 3 if c in PAUSE else 4

def protected_offsets(text, terms):
    forbidden = set()
    for m in TOKEN.finditer(text):
        forbidden.update(range(m.start() + 1, m.end()))
    for term in terms:
        start = 0
        while (i := text.find(term, start)) >= 0:
            forbidden.update(range(i + 1, i + len(term)))
            start = i + 1
    for m in re.finditer('[A-Za-z0-9À-ɏ]+|[…—―─]+', text):
        forbidden.update(range(m.start() + 1, m.end()))
    return forbidden

def visible_n(text):
    return len(TOKEN.sub('', text).strip('「」『』“”‘’（）()【】。，！？…—―─、；：,.!?;: \t'))

def partition(text, oldcuts, limit, maxrows, metrics, terms):
    blocked = protected_offsets(text, terms)
    points = p.punctuation_points(text)
    for i, ch in enumerate(text):
        if ch not in SENT | CLAUSE | OTHER:
            continue
        end = i + 1
        while end < len(text) and text[end] in SENT | CLAUSE | OTHER | PAUSE | CLOSE:
            end += 1
        if end < len(text):
            points[end] = min(points.get(end, 4), 0 if ch in SENT else 1 if ch in CLAUSE else 2)
    for cut in oldcuts:
        points.setdefault(cut, tier_at(text, cut))
        end = cut
        while end < len(text) and text[end] in PAUSE:
            end += 1
        if end != cut and end < len(text):
            points.setdefault(end, 3)
    points = {pos: tier for pos, tier in points.items() if pos not in blocked and text[pos] not in FORBID and (text[pos - 1] not in OPEN) and (not text[pos].isspace())}
    if metrics.width(text) <= limit:
        cuts = sorted((pos for pos in oldcuts if pos in points and points[pos] < 4))
        if len(cuts) >= maxrows:
            cuts = cuts[:maxrows - 1]
        ends = [0, *cuts, len(text)]
        return ([text[a:b] for a, b in zip(ends, ends[1:])], points)
    ends = [0, *sorted(points), len(text)]
    states = {(0, 0): ((0, 0, 0, 0, 0, 0), [])}
    finals = []
    for row in range(1, maxrows + 1):
        for end in ends[1:]:
            best = None
            for start in ends:
                if start >= end:
                    break
                previous = states.get((row - 1, start))
                if previous is None:
                    continue
                part = text[start:end]
                if metrics.width(part) > limit + 1e-06:
                    continue
                if start and part[0] in FORBID:
                    continue
                if not part.strip():
                    continue
                tier = points.get(end, 0) if end < len(text) else 0
                short = visible_n(part) < 4 and end < len(text) and (tier_at(text, end) != 0)
                prev = previous[0]
                score = (prev[0] + (tier == 4), prev[1] + short, prev[2] + (tier in (2, 3)), prev[3] + (tier == 1), row, prev[5] + (end < len(text) and end not in oldcuts))
                cuts = previous[1] + [end]
                key = (score, tuple((-c for c in cuts)))
                if best is None or key < best[0]:
                    best = (key, cuts)
            if best is not None:
                states[row, end] = (best[0][0], best[1])
        if (row, len(text)) in states:
            finals.append(states[row, len(text)])
    if not finals:
        return (None, points)
    _, cuts = min(finals, key=lambda x: (x[0], tuple((-c for c in x[1]))))
    return ([text[a:b] for a, b in zip([0] + cuts[:-1], cuts)], points)

def terms():
    out = {'道满先生', '晴明大人', '源信先生', '赖光先生', '北狄先生', '南蛮先生', '壹号君', '贰号君', '十二天将', '工作寮', '一条戾桥', '不由得', '禁园', '不知不觉', '和泉的织神'}
    aux = read(A / 'aux_translation_proposals.json')
    for x in aux['items']:
        if x['surface'] in ('dictionary_term', 'dictionary_name'):
            if len(x['target']) > 1:
                out.add(x['target'])
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--font-root', type=Path, default=W / 'production_fonts_20261204_r6')
    ap.add_argument('--output', type=Path, default=A / 'story_soft_wrap_plan_20261204_r7.json')
    ap.add_argument('--report', type=Path, default=A / 'story_soft_wrap_feedback_validation_20261204_r7.json')
    args = ap.parse_args()
    doc = read(INPUT)
    m = Metrics(args.font_root)
    protected = terms()
    items = []
    changed = []
    pending = []
    phrases = []
    counts = Counter()
    for frozen in doc['items']:
        x = dict(frozen)
        text = x['target_baseline']
        if ':texts[' not in x['location']:
            assert x['target'] == x['previous_layout']
            items.append(x)
            continue
        oldcuts = existing_cuts(x['previous_layout'], text)
        maxrows = int(x['height'] // x['line_height'])
        lines, points = partition(text, oldcuts, x['width_limit'], maxrows, m, protected)
        if lines is None:
            pending.append({'location': x['location'], 'source': x['source'], 'text': text, 'old': x['previous_layout'], 'old_cuts': sorted(oldcuts), 'candidates': points, 'width': m.width(text), 'limit': x['width_limit'], 'max_rows': maxrows})
            x.update(status='width_needs_semantic_review')
        else:
            target = '\n'.join(lines)
            assert target.replace('\n', '') == text
            assert [(z.start(), z[0]) for z in TOKEN.finditer(target.replace('\n', ''))] == [(z.start(), z[0]) for z in TOKEN.finditer(text)]
            widths = [m.width(line) for line in lines]
            assert max(widths) <= x['width_limit'] and len(lines) <= maxrows
            x.update(target=target, target_line_count=len(lines), line_widths=widths, width_unwrapped=m.width(text), over_15_character_evaluation=visible_n(text) > 15, status='optional_semantic_wrap_reviewed', layout_rule='无日文行数配额；保留可用标点停顿；仅宽度所迫使用已有审阅短语断点；无行长平衡目标。')
            pos = 0
            for line in lines[:-1]:
                pos += len(line)
                kind = tier_at(text, pos)
                counts['break_tier:' + str(kind)] += 1
                if kind == 4:
                    phrases.append({'location': x['location'], 'source': x['source'], 'target': target, 'offset': pos, 'left': text[:pos], 'right': text[pos:], 'old_reviewed_boundary': pos in oldcuts, 'width_unwrapped': m.width(text)})
            if target != frozen['previous_layout']:
                changed.append({'location': x['location'], 'before': frozen['previous_layout'], 'after': target, 'content_repaired': x['content_repaired'], 'widths': widths})
        items.append(x)
    output = {'title': '用户五图修正后正文：语义优先软换行', 'date': '2026-12-04', 'status': 'PASS' if not pending else 'PENDING_SEMANTIC_REVIEW', 'frozen_content': str(INPUT), 'frozen_content_sha256': sha(INPUT), 'font_root': str(args.font_root), 'provisional_font_widths': m.provisional, 'rule': '15字为评估阈值；取消历史行数配额；标点优先，宽度迫使时才允许短语边界；无均衡行长目标。', 'review_queue_count': len(pending), 'total': len(items), 'items': items, 'body_changes_after_removing_soft_breaks': 0, 'protected_controls_or_record_identity_changes': 0, 'line_length_balance_objective': False, 'runtime_tested': False}
    write(args.output, output)
    report = {'status': output['status'], 'plan': str(args.output), 'plan_sha256': sha(args.output), 'records': len(items), 'layout_or_content_changed_from_r6': len(changed), 'pending': pending, 'phrase_fallbacks': phrases, 'phrase_fallback_count': len(phrases), 'summary': dict(counts), 'body_changes_from_repaired_frozen_baseline': 0, 'changes': changed, 'font_metrics_provisional': m.provisional}
    write(args.report, report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('pending', 'phrase_fallbacks', 'changes')}, ensure_ascii=False))
    for x in pending:
        print('PENDING', json.dumps(x, ensure_ascii=False))
if __name__ == '__main__':
    main()
