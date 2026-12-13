"""Semantic soft lines over a frozen reviewed corpus and measured glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1d579e2342 as _ptp_config
from collections import Counter
import hashlib
import json
import re
import sys
from functools import lru_cache
from script_native import W
sys.path.insert(0, str(W / 'deps'))
import jieba
jieba.setLogLevel(40)
jieba.dt.tmp_dir = str(W / 'build')
ROOT = W / 'translation'
TAG = re.compile('#[A-Za-z]+(?:\\[[^\\]]*\\])?')
CLOSE = set('，。！？、；：）》」』】〕〉”’…—─～♪%％')
OPEN = set('（《「『【〔〈“‘')
PUNCT = set('，。！？、；：')
PHRASES = re.compile(_ptp_config.value('text_data_bd40c1170a'))
PROTECTED = re.compile(_ptp_config.value('text_data_190f1f1de8'))

def tokens(text):
    """A ruby tag and its exact following character span are indivisible."""
    out = []
    at = 0
    while at < len(text):
        m = TAG.match(text, at)
        if m:
            end = m.end()
            if m[0].startswith('#Kana['):
                end += int(m[0][6:].split(',')[0])
                assert '#' not in text[m.end():end] and end <= len(text)
            out.append(text[at:end])
            at = end
        else:
            out.append(text[at])
            at += 1
    return out
METRICS = json.loads((W / 'build/native_glyph_metrics.json').read_text('utf8'))

def visible(text, name='美红'):
    text = text.replace('#Name[1]', name)
    return TAG.sub('', text)

def width(text, stress=False):
    text = visible(text, '爱' * 8 if stress else '美红')
    return sum((METRICS[c]['advance_scale_1'] for c in text))

def units(text):
    text = visible(text, '爱' * 8)
    return sum((1 if ord(c) < 128 or 65377 <= ord(c) <= 65439 else 2 for c in text))

def fits(text):
    return width(text, True) <= 416 and units(text) <= 52

def wrap(text):
    ts = tokens(text)
    offsets, at = ([0], 0)
    for t in ts:
        at += len(t)
        offsets.append(at)
    forbidden = set()
    for m in PROTECTED.finditer(text):
        forbidden.update(range(m.start() + 1, m.end()))
    for m in re.finditer('『[^』#]{1,22}』', text):
        if fits(m[0]):
            forbidden.update(range(m.start() + 1, m.end()))
    for word, begin, end in jieba.tokenize(text, HMM=False):
        if re.fullmatch('[\\u3400-\\u9fff]+', word):
            forbidden.update(range(begin + 1, end))
    natural = {m.start() for m in PHRASES.finditer(text)}

    @lru_cache(None)
    def solve(start, rows_left):
        if fits(''.join(ts[start:])):
            return ([''.join(ts[start:])], [])
        if rows_left <= 1:
            return None
        valid = []
        for end in range(start + 1, len(ts)):
            line = ''.join(ts[start:end])
            if not fits(line):
                break
            left, right = (visible(ts[end - 1]), visible(ts[end]))
            if not left or not right or left[-1] in OPEN or (right[0] in CLOSE):
                continue
            if offsets[end] in forbidden:
                continue
            if left[-1].isascii() and right[0].isascii() and left[-1].isalnum() and right[0].isalnum():
                continue
            remaining = ''.join(ts[end:])
            if width(remaining, True) > 416 * (rows_left - 1) or units(remaining) > 52 * (rows_left - 1):
                continue
            if left[-1] in PUNCT:
                rank = 3
            elif offsets[end] in natural and len(visible(line)) >= 8:
                rank = 2
            elif left[-1] in '…—─' and (end < 2 or ts[end - 2] == ts[end - 1]):
                rank = 1
            else:
                rank = 0
            valid.append((rank, end))
        for rank, end in sorted(valid, reverse=True):
            tail = solve(end, rows_left - 1)
            if tail is not None:
                return ([''.join(ts[start:end])] + tail[0], [['phrase_fallback', 'ellipsis_dash_boundary', 'semantic_phrase', 'punctuation'][rank]] + tail[1])
        return None
    solution = solve(0, 3)
    assert solution is not None, ('no_safe_break', text)
    lines, reasons = solution
    assert ''.join(lines) == text and len(lines) <= 3
    return (lines, reasons)

def main():
    raw = (ROOT / 'corpus_reviewed_v2.json').read_bytes()
    groups = json.loads(raw)
    from review_phrase_breaks import reviewed_cuts
    reviewed = reviewed_cuts(groups)
    fields, inserts, layout, fallback = ({}, {}, [], [])
    counts = Counter()
    for g in groups:
        text = g['target']
        if g['kind'] == 'legacy_internal_resource_false_positive':
            continue
        body = g['kind'] in ('body', 'body_or_memo_extra')
        if body and text in reviewed:
            cuts = [0] + reviewed[text] + [len(text)]
            lines = [text[a:b] for a, b in zip(cuts, cuts[1:])]
            assert len(lines) <= 3 and all((fits(t) for t in lines)), (g['id'], lines, [width(t, True) for t in lines])
            assert all((not visible(t) or visible(t)[0] not in CLOSE for t in lines))
            token_ends = {0}
            for token in tokens(text):
                token_ends.add(max(token_ends) + len(token))
            assert set(cuts) <= token_ends
            reasons = ['reviewed_semantic_phrase'] * (len(lines) - 1)
        else:
            lines, reasons = wrap(text) if body else ([text], [])
        assert ''.join(lines) == text
        records = g['records']
        if not body:
            assert len(records) == 1
        for index, r in enumerate(records):
            key = f"{g['script']:04d}:{r['field']:08x}"
            assert key not in fields
            fields[key] = lines[index] if index < len(lines) else ''
        if len(lines) > len(records):
            assert body and all((r['opcode'] == 210 for r in records))
            inserts[f"{g['script']:04d}:{records[-1]['command']:08x}"] = lines[len(records):]
        assert TAG.findall(''.join(lines)) == TAG.findall(text)
        row = dict(id=g['id'], kind=g['kind'], lines=lines, widths=[width(t) for t in lines], stress_widths=[width(t, True) for t in lines], native_visual_units=[units(t) for t in lines], breaks=reasons, original_fragments=len(records), frozen_sha256=hashlib.sha256(text.encode('utf8')).hexdigest())
        layout.append(row)
        counts[len(lines)] += 1
        if 'phrase_fallback' in reasons:
            fallback.append(row)
    for name, value in [('field_targets.json', fields), ('soft_D2_insertions.json', inserts), ('layout_v1.json', layout), ('phrase_break_review.json', fallback)]:
        (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    report = dict(frozen_source_sha256=hashlib.sha256(raw).hexdigest(), groups=len(groups), translated_fields=len(fields), added_soft_D2_commands=sum(map(len, inserts.values())), line_distribution=dict(counts), phrase_fallback_pages=len(fallback), exact_flattened_wording=True, exact_tag_order=True, actual_metrics=True, native_cap_checked=True, font_sample='N2-v7', runtime_tested=False)
    (W / 'build/layout_summary.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
