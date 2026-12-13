"""Wrap frozen words by the title's native PGF/MIPS reader and write KAG text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import math
import re
import struct
import jieba
from extract_and_match import MESSAGE, SELECT, attrs, decode
from build_ui_resources import encode_like
from pgf_native import PGF
WORK = Path(__file__).resolve().parent
AUDIT = WORK / 'text_audit'
TAG = re.compile('\\[[^\\]]*\\]')
CLOSE = set('，。、！？：；,.!?;:）》」』】〕］｝〉”’％‰')
OPEN = set('（《「『【〔［｛〈“‘')
PUNCT = set('，。！？：；,!?;:')

def f32(number):
    return struct.unpack('<f', struct.pack('<f', number))[0]

@dataclass(frozen=True)
class Unit:
    token: str
    text: str
    size: int

class Metrics:

    def __init__(self):
        self.fonts = [PGF(p) for p in sorted((WORK / 'translated_native/font').glob('*.PGF'))]
        assert len(self.fonts) == 4
        assert all((f.glyph_for('あ')['advance'][0] == 1152 for f in self.fonts))
        self.scale = f32(17 / 18)
        self.maxima = {}

    @lru_cache(maxsize=None)
    def glyph(self, face, ch):
        glyph = self.fonts[face].glyph_for(ch)
        assert glyph is not None, (face, ch)
        advance = 0 if ch == ' ' else int(glyph['advance'][0] / 64)
        return (advance, glyph['left'], glyph['top'], glyph['w'], glyph['h'])

    @lru_cache(maxsize=160000)
    def line(self, units, name_mode='max'):
        maximum = 0
        descent = 0
        size = max((u.size for u in units), default=17)
        for face in range(4):
            normal, extra, active = (105, 0, 17)
            right = 105
            for unit in units:
                if unit.size != active:
                    normal += extra
                    extra, active = (0, unit.size)
                text = unit.text
                if unit.token in ('[firstname]', '[familyname]'):
                    text = '国' * 8 if name_mode == 'max' else '爱丽丝' if unit.token == '[firstname]' else '利德尔'
                ratio = f32(active / 17)
                delta = f32(ratio - 1)
                for ch in text:
                    advance, left, top, width, height = self.glyph(face, ch)
                    x = normal + extra
                    factor = f32(self.scale * ratio)
                    if width and height:
                        right = max(right, math.ceil(x + (left + width) * factor) + 1)
                        descent = max(descent, math.ceil((height - top) * factor) + 1)
                    normal = math.trunc(f32(normal + f32(advance * self.scale)))
                    extra = math.trunc(f32(extra + f32(advance * delta)))
            maximum = max(maximum, right - 105, normal + extra - 105)
        return (maximum, size, descent)

def tokenize(text):
    units, pending, size, position = ([], '', 17, 0)
    for match in TAG.finditer(text):
        for ch in text[position:match.start()]:
            units.append(Unit(pending + ch, ch, size))
            pending = ''
        tag = match.group()
        if tag in ('[firstname]', '[familyname]'):
            assert not pending
            units.append(Unit(tag, '国' * 8, size))
        elif tag == '[/f]':
            pending += tag
            size = 17
        else:
            parsed = re.fullmatch('\\[f size="(23|26)"\\]', tag)
            assert parsed, tag
            pending += tag
            size = int(parsed[1])
        position = match.end()
    for ch in text[position:]:
        units.append(Unit(pending + ch, ch, size))
        pending = ''
    return (units, pending)

def allowed_breaks(units):
    text = ''.join(('￼' if u.token in ('[firstname]', '[familyname]') else u.text for u in units))
    bounds, cursor = (set(), 0)
    for word in jieba.cut(text, HMM=False):
        cursor += len(word)
        bounds.add(cursor)
    result = {}
    for i in range(1, len(units)):
        left, right = (text[i - 1], text[i])
        if right in CLOSE or left in OPEN:
            continue
        if left == right and left in '…—―-':
            continue
        if left in PUNCT:
            result[i] = 'punctuation'
        elif left in '…—―' or right in '…—―':
            result[i] = 'ellipsis_or_dash_phrase_boundary'
        elif i in bounds and (not (left.isascii() and right.isascii() and left.isalnum() and right.isalnum())):
            result[i] = 'phrase'
    return result

def wrap(units, suffix, metrics):
    if not units:
        return (suffix, [], [])
    breaks = allowed_breaks(units)

    @lru_cache(maxsize=None)
    def choose(start, used_height, line_number):
        remaining = tuple(units[start:])
        width, size, descent = metrics.line(remaining)
        if width <= 355 and used_height + size + max(0, descent) <= 97:
            return ((len(units), 'page_end'),)
        if line_number >= 4:
            return None
        candidates = []
        for end in range(start + 1, len(units)):
            if end not in breaks:
                continue
            width, size, descent = metrics.line(tuple(units[start:end]))
            if width > 355:
                break
            if used_height + size + max(0, descent) > 97:
                continue
            candidates.append((end, breaks[end], size))
        candidates.sort(key=lambda item: (item[1] != 'punctuation', item[1] == 'phrase', -item[0]))
        for end, why, size in candidates:
            tail = choose(end, used_height + size + 5, line_number + 1)
            if tail is not None:
                return ((end, why),) + tail
        return None
    selected = choose(0, 0, 1)
    if selected is None:
        return (None, [], [])
    lines, evidence, start = ([], [], 0)
    for end, reason in selected:
        chunk = units[start:end]
        line = ''.join((u.token for u in chunk))
        width, size, descent = metrics.line(tuple(chunk))
        default_width = metrics.line(tuple(chunk), 'default')[0]
        lines.append(line)
        evidence.append({'start': start, 'end': end, 'reason': reason, 'max_name_width': width, 'default_name_width': default_width, 'max_font_size': size, 'descent': descent})
        start = end
    lines[-1] += suffix
    return ('[br]\n'.join(lines), lines, evidence)

def main():
    jieba.setLogLevel(40)
    metrics = Metrics()
    frozen = AUDIT / 'scenario_wording_frozen.jsonl'
    rows = [json.loads(s) for s in frozen.read_text(encoding='utf-8').splitlines()]
    by_member = defaultdict(list)
    overflows, summary, ledger = ([], Counter(), [])
    for row_number, row in enumerate(rows):
        if row_number % 10000 == 0:
            print('LAYOUT', row_number, '/', len(rows), flush=True)
        units, suffix = tokenize(row['target_styled'])
        if row['kind'] == 'choice':
            rendered = row['target_styled']
            width, size, descent = metrics.line(tuple(units))
            assert width <= 448, (row['id'], rendered, width)
            lines, evidence = ([rendered], [{'max_name_width': width, 'max_font_size': size, 'reason': 'single_line_choice'}])
        else:
            rendered, lines, evidence = wrap(units, suffix, metrics)
            if rendered is None:
                overflows.append({'id': row['id'], 'text': row['target_styled']})
                continue
        assert rendered.replace('[br]', '').replace('\n', '') == row['target_styled'], row['id']
        assert re.findall('\\[(?!br\\])[^\\]]*\\]', rendered) == TAG.findall(row['target_styled'])
        summary[f"{row['kind']}_{len(lines)}_lines"] += 1
        entry = {'id': row['id'], 'member': row['member'], 'kind': row['kind'], 'rendered': rendered, 'lines': evidence, 'wording_sha256': row['target_styled_sha256']}
        ledger.append(entry)
        by_member[row['member']].append((row, rendered))
    (AUDIT / 'layout_overflows.json').write_text(json.dumps(overflows, ensure_ascii=False, indent=2), encoding='utf-8')
    if overflows:
        print('OVERFLOWS', len(overflows), overflows[:8])
        raise SystemExit(1)
    for member, entries in by_member.items():
        raw = (WORK / 'native_extract' / member).read_bytes()
        original = decode(raw)
        edits = []
        for row, rendered in entries:
            start = row['source_offset_chars']
            if row['kind'] == 'body':
                match = MESSAGE.match(original, start)
                assert match and match[2] == row['body_raw']
                edits.append((match.start(2), match.end(2), '\n' + rendered + '\n'))
            else:
                match = SELECT.match(original, start)
                assert match and match[0] == row['control']
                attr = re.search('\\b(word|text)\\s*=\\s*(["\\\'])(.*?)\\2', match[0])
                assert attr and attr[3] == row['source']
                assert attr[2] not in rendered
                edits.append((start + attr.start(3), start + attr.end(3), rendered))
        revised = original
        for start, end, target in sorted(edits, reverse=True):
            revised = revised[:start] + target + revised[end:]
        assert len(MESSAGE.findall(original)) == len(MESSAGE.findall(revised))
        assert re.findall('^\\*[^\\r\\n]+', original, re.M) == re.findall('^\\*[^\\r\\n]+', revised, re.M)
        target = WORK / 'translated_native' / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encode_like(raw, revised))
    (AUDIT / 'scenario_layout.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in ledger)), encoding='utf-8')
    report = {'frozen_wording_sha256': hashlib.sha256(frozen.read_bytes()).hexdigest(), 'records': len(rows), 'scripts': len(by_member), 'line_counts': dict(summary), 'width': 355, 'name_stress_length_each': 8, 'font_sizes_preserved': [17, 23, 26], 'coordinates_preserved': [0, 160, 105, 15], 'native_spacing': 5, 'runtime_tested': False, 'new_click_or_page_boundaries': 0, 'measurement': 'B99AC truncated PGF advance; BCF20 ordinary step trunc(advance*17/18); BD00C additional step trunc(advance*(style/17-1)), without a second global scale; four faces; ink+shadow bounds', 'automatic_wrap_threshold_override_pending': True}
    (AUDIT / 'scenario_layout_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report)
if __name__ == '__main__':
    main()
