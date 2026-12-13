"""Punctuation-first soft wrapping against proved Utage UGUI geometry."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from collections import Counter
import math
import re
import numpy as np
from PIL import ImageFont
from prepare_story import source_rows
ATOM = re.compile('<[^>]*>|[^\\r\\n]')
PRIMARY = '，。！？!?'
SECONDARY = '；：、;:'
NO_HEAD = '，。！？；：、,.!?;:）】》〉」』”’％%'
NO_TAIL = '（【《〈「『“‘'
PHRASES = ['但是', '不过', '然而', '可是', '所以', '因此', '于是', '虽然', '因为', '如果', '毕竟', '而且', '只是', '至于', '即使', '随着', '为了', '看来', '或许', '好像', '还是', '然后', '就这样', '与此同时', '不知', '似乎', '只要', '无论', '现在', '尽管', '既然', '否则', '同时', '此时', '对方', '自己', '我们', '他们', '她们', '这时', '那时', '已经', '原来', '难道', '实在']

class Metrics:

    def __init__(self, font_size=30, spacing=2):
        self.font = ImageFont.truetype(str(FONTS / 'ChillRoundFRegular.otf'), font_size)
        self.size, self.spacing = (font_size, spacing)
        self.ignore = '…‒–—―⁓〜〰'
        self.cache = {}
        self.macros = _ptp_config.value('self_b7f13b8510')

    def expand(self, atom):
        if atom.startswith('<param='):
            key = atom[7:-1]
            if key in self.macros:
                return self.macros[key]
            if key.startswith('OrderTbl['):
                return '格蕾奥妮' if not key.endswith('.param_name') else '威严'
            if key.startswith('NameTbl['):
                if key.endswith('.sex'):
                    return '未分化'
                return '思索之道'
            if key.startswith('EveCountTbl['):
                return '999'
            raise ValueError('Unknown dynamic expansion: ' + key)
        return '' if atom.startswith('<') else atom

    def width(self, atoms):
        text = ''.join((self.expand(a) for a in atoms))
        width = 0
        for i, char in enumerate(text):
            if char not in self.cache:
                self.cache[char] = math.floor(self.font.getlength(char) + 0.5)
            width += self.cache[char]
            if i and (not (char == text[i - 1] and char in self.ignore)):
                width += self.spacing
        return width

def is_visible(atom):
    return not atom.startswith('<') or atom.startswith('<param=')

def wrap(text, metrics, width, max_lines):
    original = text.replace('\r', '').replace('\n', '')
    atoms = ATOM.findall(original)
    if not atoms:
        return (original, [], [])
    breaks, phrase_cuts = ([], [])
    start, i, latest = (0, 0, {1: [], 2: [], 3: []})
    while i < len(atoms):
        current = atoms[i]
        visible_remaining = [a for a in atoms[i + 1:] if is_visible(a)]
        span_width = metrics.width(atoms[start:i + 1])
        if current in PRIMARY and 0 < span_width <= width and visible_remaining:
            latest[1].append(i + 1)
        elif current in SECONDARY and span_width <= width:
            latest[2].append(i + 1)
        if not current.startswith('<') and any((''.join(atoms[i:i + len(p)]) == p for p in PHRASES)) and (i > start) and (metrics.width(atoms[start:i]) <= width):
            latest[3].append(i)
        if span_width > width:
            options = [(rank, points[-1]) for rank, points in latest.items() if points and points[-1] > start]
            if options:
                rank, end = min(options)
            else:
                end, rank = (i, 4)
            while end > start + 1 and (atoms[end] in NO_HEAD or atoms[end - 1] in NO_TAIL):
                end -= 1
            if end <= start:
                raise ValueError('A single atom exceeds display width')
            breaks.append(end)
            if rank >= 3:
                phrase_cuts.append({'at': end, 'left': ''.join(atoms[max(start, end - 12):end]), 'right': ''.join(atoms[end:end + 12]), 'rank': rank})
            start, i, latest = (end, end, {1: [], 2: [], 3: []})
            continue
        i += 1
    final = [0] + breaks + [len(atoms)]
    optional = []
    for a, b in zip(final, final[1:]):
        part = atoms[a:b]
        if len([v for v in part if is_visible(v)]) <= 15:
            continue
        for j in range(a, b):
            if atoms[j] not in PRIMARY:
                continue
            if metrics.width(atoms[a:j + 1]) >= metrics.size * 8 and metrics.width(atoms[j + 1:b]) >= metrics.size * 6:
                optional.append(j + 1)
    for end in optional:
        if len(breaks) + 1 < max_lines:
            breaks.append(end)
    breaks = sorted(set(breaks))
    final = [0] + breaks + [len(atoms)]
    lines = [''.join(atoms[a:b]) for a, b in zip(final, final[1:])]
    output = '\n'.join(lines)
    assert output.replace('\n', '') == original
    return (output, [metrics.width(ATOM.findall(line)) for line in lines], phrase_cuts)

def main():
    rows = load(ANALYSIS / 'story-cells.prepared.json')
    source = source_rows()
    normal = Metrics()
    line_pitch = int(math.ceil(float(np.float32(30) * np.float32(np.float32(1.2000000476837158) + np.float32(0.2)))))
    assert line_pitch in (42, 43)
    max_normal = 1 + (160 - 30) // line_pitch
    full_rows = 1 + (590 - 30) // line_pitch
    styled, errors, cuts = ([], [], [])
    for row in rows:
        if row['kind'] == 'input_question':
            item = {**row, 'target': row['target_wording'], 'layout': 'native input dialog'}
        else:
            full = row['selector'].startswith('ED:') and 2437 <= int(row['selector'].split(':')[1]) <= 3176
            width, maxrows = (970, full_rows) if full else (935, max_normal)
            target, widths, phrase = wrap(row['target_wording'], normal, width, maxrows)
            item = {**row, 'target': target, 'line_widths': widths, 'available_width': width, 'available_height': 590 if full else 160, 'max_lines': maxrows, 'line_pitch': line_pitch, 'layout': 'full' if full else 'normal'}
            if len(widths) > maxrows:
                errors.append({'selector': row['selector'], 'error': 'too_many_rows', 'rows': len(widths), 'maximum': maxrows})
            if any((w > width for w in widths)):
                errors.append({'selector': row['selector'], 'error': 'width'})
            for c in phrase:
                cuts.append({'selector': row['selector'], **c})
        styled.append(item)
    write(ANALYSIS / 'story-cells.layout.json', styled)
    write(ANALYSIS / 'layout-phrase-review.json', cuts)
    write(ANALYSIS / 'layout-errors.json', errors)
    write(ANALYSIS / 'layout-report.json', {'ordinary_rect': [935, 160], 'full_rect': [970, 590], 'ordinary_size': 30, 'spacing': 2, 'font': str(FONTS / 'ChillRoundFRegular.otf'), 'font_sha256': sha(FONTS / 'ChillRoundFRegular.otf'), 'line_pitch': line_pitch, 'ordinary_max_lines': max_normal, 'full_max_lines': full_rows, 'source_methods': ['Utage.UguiNovelTextGeneratorInfo.BuildTextArea', 'Utage.UguiNovelTextGeneratorInfo.ClacXPosition', 'Utage.WrapperUnityVersion.GetCharacterInfoWidth', 'Utage.UguiNovelText.GetTotalLineHeight'], 'measurement': 'FreeType hinted integer advance plus Utage per-character spacing, repeated pause spacing suppressed; Unity raster advance runtime comparison unavailable', 'dynamic_name_stress': 'five CJK characters; original input limit five', 'phrase_boundaries_to_review': len(cuts), 'errors': len(errors), 'flat_text_equal_all': True, 'runtime_tested': False})
    print('Layout', len(styled), 'changed', sum((r['target'] != r['target_wording'] for r in styled)), 'phrase cuts', len(cuts), 'errors', len(errors), 'pitch', line_pitch, 'ordinary maxrows', max_normal)
if __name__ == '__main__':
    main()
