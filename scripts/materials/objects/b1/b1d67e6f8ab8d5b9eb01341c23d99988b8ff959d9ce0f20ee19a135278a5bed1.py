"""Measure shipped soft breaks using the shipped dialogue kerning table."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_e1533cfc84'))
from wrap_common import *
import collections
import gzip
import re
import struct
from functools import lru_cache
WIDTH = 815
CONTROLS = '#$@~^'
CLOSERS = '」』）】》〉〕”’'
OPENERS = '（《「『【〔〈([{<“‘'
FORBIDDEN_START = '。，！？；：、）》」』】〕〉％…—～,.!?;:)]}>”’'
NATIVE = (PRIOR_WORK / 'full_fonts/KERNING.BIN').read_bytes()
METRICS = {}
for index in range(struct.unpack_from('<I', NATIVE)[0]):
    row = NATIVE[4 + 28 * index:4 + 28 * (index + 1)]
    raw_key = struct.unpack_from('<I', row)[0]
    char = raw_key.to_bytes(3, 'big').rstrip(b'\x00').decode('utf8')
    METRICS[char] = struct.unpack_from('<H', row, 8)[0]

def measure(text, name='纮可纮可纮可'):
    chars = [c for c in text.replace('&', name) if c not in CONTROLS]
    return sum((METRICS.get(c, 36) - 8 for c in chars)) + (8 if chars else 0)

def kind(left, right):
    left = left.rstrip(CLOSERS + CONTROLS)
    if not left:
        return 'internal'
    if left[-1] in '。！？!?':
        return 'sentence'
    if left[-1] in '，,':
        return 'comma'
    if left[-1] in '；：、;:':
        return 'other'
    if left[-1] in '…—―' or right.lstrip(CONTROLS)[:1] in ('…', '—', '―'):
        return 'special'
    return 'internal'

def valid_cut(text, cut):
    left = text[:cut].rstrip(CONTROLS)
    right = text[cut:].lstrip(CONTROLS)
    return bool(left and right and (left[-1] not in OPENERS) and (right[0] not in FORBIDDEN_START) and (text[cut - 1] not in CONTROLS) and (text[cut] not in CONTROLS))

def punctuation_plans(text):
    candidates = [i for i in range(1, len(text)) if valid_cut(text, i) and kind(text[:i], text[i:]) in ('sentence', 'comma', 'other')]

    @lru_cache(None)
    def solve(start, remaining):
        if measure(text[start:]) <= WIDTH:
            return [[text[start:]]]
        if remaining == 1:
            return []
        result = []
        for cut in candidates:
            if cut <= start or measure(text[start:cut]) > WIDTH:
                continue
            for tail in solve(cut, remaining - 1):
                result.append([text[start:cut]] + tail)
        return result
    return solve(0, 3)

def main():
    rows = json.loads(gzip.decompress((WORK / 'baseline-pages.json.gz').read_bytes()))
    internal = []
    invalid = []
    mergeable = []
    for r in rows:
        lines = r['baseline'].split('\\')
        position = 0
        for line in lines[:-1]:
            position += len(line)
            if not valid_cut(r['frozen'], position):
                invalid.append({**r, 'cut': position})
        if any((kind(a, b) == 'internal' for a, b in zip(lines, lines[1:]))):
            internal.append({**r, 'widths': [measure(s) for s in lines], 'whole_width': measure(r['frozen']), 'punctuation_plans': punctuation_plans(r['frozen'])})
        if len(lines) > 1 and measure(r['frozen']) <= WIDTH:
            mergeable.append(r)
    save(REPORT / 'internal-width-review.json', internal)
    save(REPORT / 'forbidden-break-review.json', invalid)
    save(REPORT / 'fitting-multiline-review.json', mergeable)
    text = []
    for r in internal:
        text.extend([f"{r['ordinal']} {r['file']} [{r['message_index']}] whole={r['whole_width']} widths={r['widths']}", 'JP ' + r['source'], 'OLD ' + r['baseline'].replace('\\', ' / ')])
        for plan in r['punctuation_plans']:
            text.append('PUNCT ' + ' / '.join(plan) + ' ' + str([measure(s) for s in plan]))
    (WORK / 'internal-measured-review.txt').write_text('\n'.join(text), encoding='utf8')
    progress(f'继续逐页语义复核，句中断行涉及{len(internal)}页；已核算实际字宽并枚举三行内的标点分行方案，另检查到{len(invalid)}处禁则断点，{len(mergeable)}页完整句可在单行内显示。')
    print(json.dumps({'internal_pages': len(internal), 'invalid_cuts': len(invalid), 'fitting_multiline': len(mergeable)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
