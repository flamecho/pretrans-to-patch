from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import collections
import functools
import hashlib
import json
import re
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'pydeps'), str(W / 'tools312'), str(W)]
from PIL import ImageFont
OUT = W / 'layout_narrow2_audit_20261212'
FONT = ImageFont.truetype(_ptp_config.value('input_a3d3809ea0'), 45)
PITCH = FONT.getlength('国国') - FONT.getlength('国') - 45 * 0.028
MAXWIDTH = 1150 - 2 * PITCH
CLOSERS = '」』】）》）〕〉”’'
LEADING = '，。、！？；：,.!?;:' + CLOSERS
OPENERS = '「『【《（〔〈“‘'

@functools.lru_cache(maxsize=200000)
def width(text):
    t = re.sub('\\$([^$]*)\\$', '\\1', text).replace('&', '国国国国国')
    return FONT.getlength(t) - max(0, len(t) - 1) * 45 * 0.028

def spans(t):
    ranges = []
    for m in re.finditer('\\$[^$]*\\$|[A-Za-z0-9０-９]+(?:[.:：・·/][A-Za-z0-9０-９]+)*|&(?:小姐|先生|大人|女士|阁下)?', t):
        ranges.append(m.span())
    for token in ['亚历山大', '亚历克', '萨宾', '马埃尔', '梅尔', '拉法', '拉斐尔', '乔纳斯', '蒙特贝罗', '别列津斯基', '贝列津斯基', '维斯纽尔', '炼狱馆', '迪厄多内', '修道院长', '吸血鬼', '蒙特贝洛']:
        for m in re.finditer(re.escape(token) + '(?:小姐|先生|大人|女士|阁下)?', t):
            ranges.append(m.span())
    return ranges

def safe(t, pos, ranges):
    if not 0 < pos < len(t):
        return False
    if t[pos] in LEADING or t[pos - 1] in OPENERS:
        return False
    if any((a < pos < b for a, b in ranges)):
        return False
    if t[pos - 1] in '…―—' and t[pos] == t[pos - 1]:
        return False
    return True

def boundaries(t):
    ranges = spans(t)
    out = {}
    for m in re.finditer('[。！？；，、：]+[' + re.escape(CLOSERS) + ']*', t):
        pos = m.end()
        if safe(t, pos, ranges):
            out[pos] = 'punctuation'
    return (out, ranges)

def run():
    rows = json.loads((OUT / 'records_before.json').read_text(encoding='utf-8'))
    overrides_path = OUT / 'phrase_overrides.json'
    overrides = json.loads(overrides_path.read_text(encoding='utf-8')) if overrides_path.exists() else {}
    directives = OUT / 'phrase_cuts.tsv'
    if directives.exists():
        review = json.loads((OUT / 'phrase_review_needed_original.json').read_text(encoding='utf-8'))
        for line in directives.read_text(encoding='utf-8').splitlines():
            if not line or line.startswith('#'):
                continue
            idx, phrases = line.split('\t', 1)
            record = review[int(idx)]
            t = record['flat']
            positions = []
            for phrase in phrases.split('|'):
                assert t.count(phrase) == 1, (idx, phrase, t)
                positions.append(t.index(phrase) + len(phrase))
            parts = []
            last = 0
            for position in sorted(positions) + [len(t)]:
                parts.append(t[last:position])
                last = position
            overrides[record['key']] = {'flat_sha256': record['flat_sha256'], 'parts': parts}
    result = []
    pending = []
    need_phrase = []
    for r in rows:
        if max(r['widths'], default=0) <= MAXWIDTH + 1e-05:
            continue
        t = r['text'].replace('\\', '')
        key = f"{r['script']}:{r['line']}"
        allowed, protected = boundaries(t)
        cursor = 0
        for old in r['text'].split('\\')[:-1]:
            cursor += len(old)
            if safe(t, cursor, protected):
                allowed.setdefault(cursor, 'prior_review')
        if key in overrides:
            override = overrides[key]
            assert override['flat_sha256'] == hashlib.sha256(t.encode()).hexdigest(), key
            parts = override['parts']
            assert ''.join(parts) == t, key
            at = 0
            for part in parts[:-1]:
                at += len(part)
                assert safe(t, at, protected), (key, parts, at)
                allowed[at] = 'reviewed_phrase'
        points = [0] + sorted(allowed) + [len(t)]

        @functools.lru_cache(None)
        def solve(at):
            if at == len(t):
                return ((0, 0, ()), [])
            candidates = []
            for end in points:
                if end <= at:
                    continue
                segment = t[at:end]
                if width(segment) > MAXWIDTH + 1e-05:
                    continue
                rest = solve(end)
                if rest is None:
                    continue
                score, parts = rest
                phrase_cost = 0 if end == len(t) or allowed[end] == 'punctuation' else 1
                newscore = (score[0] + phrase_cost, score[1] + 1, (-end,) + score[2])
                candidates.append((newscore, [segment] + parts))
            return min(candidates, key=lambda x: x[0]) if candidates else None
        solved = solve(0)
        if solved is None:
            pending.append(r)
            ppoints = [0] + [x for x in points[1:-1] if allowed[x] == 'punctuation'] + [len(t)]
            longparts = [t[a:b] for a, b in zip(ppoints, ppoints[1:]) if width(t[a:b]) > MAXWIDTH + 1e-05]
            need_phrase.append({'key': key, 'flat': t, 'flat_sha256': hashlib.sha256(t.encode()).hexdigest(), 'long_clauses': longparts})
            continue
        _, parts = solved
        new = '\\'.join(parts)
        assert new.replace('\\', '') == t
        if len(parts) > 3:
            pending.append(dict(r, reason='more_than_three_lines', proposed=new))
        pos = 0
        breaks = []
        for part in parts[:-1]:
            pos += len(part)
            breaks.append({'offset': pos, 'basis': allowed[pos]})
        result.append({'script': r['script'], 'line': r['line'], 'command': r['command'], 'before': r['text'], 'after': new, 'widths': [round(width(s), 4) for s in parts], 'breaks': breaks})
    (OUT / 'plan.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'pending.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'phrase_review_needed.json').write_text(json.dumps(need_phrase, ensure_ascii=False, indent=2), encoding='utf-8')
    original = OUT / 'phrase_review_needed_original.json'
    if not original.exists():
        original.write_text(json.dumps(need_phrase, ensure_ascii=False, indent=2), encoding='utf-8')
    compact = '\n'.join((f"{i}\t{x['key']}\t{x['flat']}\tLONG={' | '.join(x['long_clauses'])}" for i, x in enumerate(need_phrase)))
    (OUT / 'phrase_review_needed.txt').write_text(compact, encoding='utf-8')
    short = [x for x in result if any((len(re.sub('\\$', '', t)) < 5 for t in x['after'].split('\\')))]
    (OUT / 'short_line_review.json').write_text(json.dumps(short, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'oldmax': 1150, 'pitch': PITCH, 'newmax': MAXWIDTH, 'needed': len(result) + len(need_phrase), 'planned': len(result), 'pending': len(pending), 'phrase_review': len(need_phrase), 'short_review': len(short), 'line_counts': dict(collections.Counter((len(x['after'].split('\\')) for x in result)))}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    run()
