"""Title-local measured soft wrapping; no wording or control-token rewriting."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import collections
import functools
import hashlib
import json
import re
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
import freetype
from build_ledger import TOKEN
from surface_metrics import config_for
FONT = _ptp_config.value('input_ae21ef3335')
FACES = {}
OPENING = set('（([｛{「『【《〈“‘')
CLOSING = set('，。！？、；：,.!?;:）)]｝}」』】》〉”’')
PRIMARY = set('。，！？,.!?')
SECONDARY = set('；：、;:')
MACROS = {'@Vs00': ('麻黄', '汉' * 5), '@Vs01': ('晶', '汉' * 5), '主人公名前': ('晶', '汉' * 5)}
CONFIG = {'body': (16, 660, 3), 'novel': (16, 780, 12), 'choice': (18, 690, 1), 'choice_commander': (16, 780, 1), 'chapter': (15, 740, 3), 'settings': (18, 720, 2), 'ui': (16, 530, 3), 'name': (16, 360, 1), 'save_title': (16, 650, 2), 'save_subtitle': (16, 650, 2), 'bonus_title': (16, 650, 2), 'movie_label': (16, 400, 1)}

@functools.lru_cache(maxsize=None)
def glyph(c, size):
    if size not in FACES:
        face = freetype.Face(FONT)
        face.set_char_size(size * 64, size * 64, 128, 128)
        FACES[size] = face
    face = FACES[size]
    assert face.get_char_index(ord(c)) or c in '\t\n\r', (repr(c), hex(ord(c)))
    face.load_char(c, freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_BITMAP)
    g = face.glyph
    return ((g.advance.x + 115) / 64, g.metrics.horiBearingX / 64, (g.metrics.horiBearingX + g.metrics.width) / 64)

def atoms(s):
    out = []
    at = 0
    for m in TOKEN.finditer(s):
        out.extend(s[at:m.start()])
        out.append(m[0])
        at = m.end()
    out.extend(s[at:])
    return out

def visible(a, worst=False):
    if a in MACROS:
        return MACROS[a][int(worst)]
    if a.startswith('@'):
        return ''
    return a

def measure(seq, size, worst=False):
    if isinstance(seq, str):
        seq = atoms(seq)
    pen = 0
    right = 0
    for a in seq:
        for c in visible(a, worst):
            adv, left, end = glyph(c, size)
            right = max(right, pen + end)
            pen += adv
    return max(pen, right)

def opportunities(seq):
    result = {}
    visible_indexes = [i for i, a in enumerate(seq) if visible(a)]
    for k, i in enumerate(visible_indexes[:-1]):
        a = visible(seq[i])
        j = visible_indexes[k + 1]
        b = visible(seq[j])
        if b[0] in CLOSING or a[-1] in OPENING:
            continue
        at = i + 1
        while at < len(seq) and seq[at] in ('@I', '@K'):
            at += 1
        if a[-1] in PRIMARY:
            result[at] = 0
        elif a[-1] in SECONDARY:
            result[at] = 1
        elif a[-1] in '…—―':
            if b[0] in '…—―':
                continue
            if b[0] in '我你他她但可所这那不没就又还因既只怎为要如或':
                result[at] = 2
        elif a[-1] == ' ' or b[0] == ' ':
            result[at] = 2
    return result

def wrap(r, phrase_breaks=None):
    raw = r['frozen_translation']
    flat = raw.replace('\r', '').replace('\n', '')
    seq = atoms(flat)
    (size, width, maxrows), evidence = config_for(r, CONFIG)
    if r['source'].startswith('BONUS STORY %03d'):
        out = '已解锁额外剧情 %03d\n%s'
        assert out.replace('\n', '') == flat
        return (out, dict(key=r['key'], layout=r['layout'], size=size, width_limit=width, maxrows=maxrows, rows=2, text=out, dynamic_format=True, evidence=evidence))
    if r['source_display'] == '%s %sでよろしいですか？':
        out = '确定使用%s %s\n这个姓名吗？'
        expanded = out.replace('%s', '汉' * 5)
        assert all((measure(s, size) <= width for s in expanded.splitlines())), (width, expanded)
        assert out.replace('\n', '') == flat
        return (out, dict(key=r['key'], layout=r['layout'], size=size, width_limit=width, maxrows=maxrows, rows=2, text=out, dynamic_format=True, evidence=evidence))
    opts = opportunities(seq)
    manual = (phrase_breaks or {}).get(r['key'], [])
    for char_at in manual:
        at = 0
        for i, a in enumerate(seq):
            at += len(a)
            if at == char_at:
                end = i + 1
                while end < len(seq) and (not visible(seq[end]) or visible(seq[end])[0] in CLOSING):
                    end += 1
                if end < len(seq):
                    opts.setdefault(end, 3)
                break
        else:
            raise AssertionError((r['key'], char_at))
    latin_spans = [m.span() for m in re.finditer("[A-Za-z]+(?:['’][A-Za-z]+)*(?: +[A-Za-z]+(?:['’][A-Za-z]+)*)+", flat)]
    char_at = 0
    for i, a in enumerate(seq):
        char_at += len(a)
        if any((lo < char_at < hi for lo, hi in latin_spans)):
            opts.pop(i + 1, None)
    advances = [0.0]
    ink = []
    for a in seq:
        pen = advances[-1]
        right = pen
        for c in visible(a, True):
            adv, left, glyph_right = glyph(c, size)
            right = max(right, pen + glyph_right)
            pen += adv
        advances.append(pen)
        ink.append(right)

    @functools.lru_cache(maxsize=None)
    def span(a, b):
        return max(advances[b], max(ink[a:b], default=advances[a])) - advances[a]

    @functools.lru_cache(maxsize=None)
    def solve(start, remaining):
        if span(start, len(seq)) <= width:
            return (len(seq),)
        if remaining <= 1:
            return None
        allowed = [p for p in opts if p > start and span(start, p) <= width]
        for level in range(4):
            for end in sorted([p for p in allowed if opts[p] == level], reverse=True):
                tail = solve(end, remaining - 1)
                if tail:
                    return (end,) + tail
        return None
    ends = solve(0, maxrows)
    if ends is None:
        return (None, dict(key=r['key'], member=r['member'], line=r['line'], layout=r['layout'], text=flat, width=width, maxrows=maxrows, total_width=span(0, len(seq)), punctuation=sorted(opts)))
    if len(ends) == 1 and maxrows > 1 and (len(''.join((visible(a) for a in seq))) > 15):
        candidates = []
        for p, level in opts.items():
            if level == 0 and span(0, p) >= 150 and (span(p, len(seq)) >= 150):
                candidates.append(p)
        if candidates:
            end = candidates[0]
            ends = (end, len(seq))
    rows = []
    start = 0
    for end in ends:
        rows.append(''.join(seq[start:end]))
        start = end
    out = '\n'.join(rows)
    assert out.replace('\n', '') == flat
    assert TOKEN.findall(out) == TOKEN.findall(raw)
    for row_index, row in enumerate(rows):
        v = ''.join((visible(a) for a in atoms(row))).lstrip()
        assert not v or v[0] not in CLOSING or row_index == 0, (r['key'], repr(row))
        assert measure(row, size, True) <= width + 0.01
    assert not re.search('[A-Za-z] *\\n *[A-Za-z]', out), (r['key'], out)
    result = dict(key=r['key'], layout=r['layout'], size=size, width_limit=width, maxrows=maxrows, rows=len(rows), row_widths_default=[round(measure(row, size), 4) for row in rows], row_widths_name5=[round(measure(row, size, True), 4) for row in rows], phrase_cuts=[p for p in ends[:-1] if opts.get(p) == 3], text=out)
    result['evidence'] = evidence
    return (out, result)

def main():
    ledger = json.loads((W / 'translation_ledger_frozen.json').read_text('utf-8'))
    phrasefile = W / 'phrase_breaks.json'
    phrases = json.loads(phrasefile.read_text('utf-8')) if phrasefile.exists() else {}
    laid = []
    failed = []
    for r in ledger:
        if r['category'] in ('default_name', 'dynamic_choice_name', 'save_title', 'save_subtitle'):
            laid.append(dict(key=r['key'], layout=r['layout'], text=r['frozen_translation'], rows=1))
            continue
        out, info = wrap(r, phrases)
        if out is None:
            failed.append(info)
        else:
            laid.append(info)
    (W / 'layout_records.json').write_text(json.dumps(laid, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'layout_needs_review.json').write_text(json.dumps(failed, ensure_ascii=False, indent=2), 'utf-8')
    print('LAYOUT', len(laid), 'NEEDS_REVIEW', len(failed), 'CLASSES', dict(collections.Counter((r['layout'] for r in failed))))
    for r in failed[:100]:
        print(r['key'], r['layout'], r['text'])
if __name__ == '__main__':
    main()
