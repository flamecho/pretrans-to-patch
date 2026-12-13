"""Semantic soft-line planning from frozen translations and final native metrics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_040fbff805 as _ptp_config
from collections import Counter
from functools import lru_cache
import itertools
import logging
import math
import re
import jieba
from make_preview import framework
from project import *
MAXIMUM = 1269.199951171875
MAX_ROWS = 3
SIZE = 52.0
CLOSING = set('，。！？、；：）〕〉》」』】〗〙〛’”.,!?;:%％')
OPENING = set('（〔〈《「『【〖〘〚‘“')
PRIMARY_PUNCT = set('，。！？!?')
SECONDARY_PUNCT = set('；：、;:')
FRAGMENT_HEAD = ('的', '地', '得', '了', '着', '过', '吗', '呢', '吧', '啊', '呀', '么', '们')
BAD_LEFT = ('的', '地', '得', '把', '被', '将', '让', '给', '从', '对', '和', '与', '及', '或', '跟', '在', '就', '要', '像是', '做出', '带到', '带到了', '定为', '低', '优先')
PHRASE_HEADS = ('但是', '不过', '然而', '可是', '所以', '因此', '因为', '于是', '如果', '虽然', '而且', '并且', '只有', '只要', '无论', '不管', '同时', '随后', '接着', '然后', '结果', '明明', '毕竟', '为了', '以为', '觉得', '希望', '想要', '不由得', '没想到', '说起来', '总觉得')
PROTECTED = _ptp_config.value('protected_fde48b021d')
jieba.setLogLevel(logging.ERROR)
for word in PROTECTED:
    jieba.add_word(word, 10000000)

def atoms(text):
    return re.findall('<pf>|.', text)

def visible_length(text):
    return len(text.replace('<pf>', '瑞希').strip(''.join(OPENING | CLOSING)))

def geometry():
    root = WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs/Data/data.unity3d'
    env = framework(root)
    by_id = {o.path_id: o for o in env.objects if o.assets_file.name == 'level7'}
    current = 476
    chain = []
    while current:
        d = by_id[current].read_typetree()
        chain.append({'id': current, 'tree': d})
        current = d['m_Father']['m_PathID']
    width, height = (1920.0, 1080.0)
    for entry in reversed(chain):
        d = entry['tree']
        if 'm_SizeDelta' in d:
            width = width * (d['m_AnchorMax']['x'] - d['m_AnchorMin']['x']) + d['m_SizeDelta']['x']
            height = height * (d['m_AnchorMax']['y'] - d['m_AnchorMin']['y']) + d['m_SizeDelta']['y']
        entry['resolved_width'], entry['resolved_height'] = (width, height)
    body = by_id[476].read_typetree()
    panel = by_id[body['m_Father']['m_PathID']].read_typetree()
    print('GEOMETRY_CHAIN', [(r['id'], r['tree'].get('m_SizeDelta')) for r in chain])
    width = 1920.0 + body['m_SizeDelta']['x']
    height = panel['m_SizeDelta']['y'] + body['m_SizeDelta']['y']
    assert abs(width - MAXIMUM) < 0.01
    text = by_id[739].read_typetree()
    assert text['m_FontData']['m_FontSize'] == 52 and text['m_FontData']['m_HorizontalOverflow'] == 0
    return {'body_component': ['level7', 739], 'body_rect': ['level7', 476], 'canvas_reference': [1920, 1080], 'width': width, 'height': height, 'font_settings': text['m_FontData'], 'hierarchy': chain, 'max_native_storage_rows': 3, 'source': 'EventTalk.SetMessage 0x20D7120', 'newline': 'native Concat(previous, row, newline); actual newline pointer proven through RELATIVE relocation', 'name_limit': 5, 'name_limit_source': 'level8 InputField 153.m_CharacterLimit', 'line_pitch': 52 / 28 * 28.84000015258789 * text['m_FontData']['m_LineSpacing'], 'runtime_tested': False}

class Metrics:

    def __init__(self):
        audit = load(WORK / 'full_font_audit.json')
        self.glyph = {chr(r['codepoint']): r for r in audit['glyphs']}

    def expanded(self, text, name='瑞希'):
        return text.replace('<pf>', name)

    @lru_cache(maxsize=250000)
    def width(self, text, name='瑞希'):
        pen, left, right = (0.0, 0.0, 0.0)
        for char in self.expanded(text, name):
            g = self.glyph[char]
            v = g['vert']
            left = min(left, pen + v['x'])
            right = max(right, pen + v['x'] + v['width'])
            pen += g['advance']
        return max(pen, right) * SIZE / 28

    def fits(self, text):
        return self.width(text, '瑞希') <= MAXIMUM + 1e-05 and self.width(text, '田田田田田') <= MAXIMUM + 1e-05

def boundaries(text):
    tokens = atoms(text)
    offsets = [0]
    for token in tokens:
        offsets.append(offsets[-1] + len(token))
    at_offset = {offset: i for i, offset in enumerate(offsets)}
    protected = set()
    for term in PROTECTED:
        for match in re.finditer(re.escape(term), text):
            protected.update(range(match.start() + 1, match.end()))
    words = set()
    cursor = 0
    for word in jieba.cut(text.replace('<pf>', '瑞希'), HMM=False):
        cursor += len(word)
        words.add(cursor)
    words = set()
    cursor = 0
    for word in jieba.cut(text, HMM=False):
        cursor += len(word)
        words.add(cursor)
    result = {}
    for index in range(1, len(tokens)):
        offset = offsets[index]
        left, right = (text[:offset], text[offset:])
        if offset in protected or right[0] in CLOSING or left[-1] in OPENING:
            continue
        if right[0].isspace() or left[-1].isspace():
            continue
        if left[-1] in '…—―' and right[0] == left[-1]:
            continue
        previous = left.rstrip('」』”’）】')
        mark = previous[-1] if previous else ''
        if mark in PRIMARY_PUNCT:
            tier, label = (0, 'sentence/comma')
        elif mark in SECONDARY_PUNCT:
            tier, label = (1, 'other punctuation')
        elif mark in '…—―' and visible_length(previous.rstrip('…—―')) >= 4 and (visible_length(right) >= 4):
            tier, label = (2, 'contextual ellipsis/dash')
        elif right[0] in '—―' and left[-1] not in OPENING and (visible_length(left) >= 5) and (visible_length(right.lstrip('—―')) >= 4):
            tier, label = (2, 'contextual before dash')
        elif offset in words and (not right.startswith(FRAGMENT_HEAD)) and (not left.endswith(BAD_LEFT)):
            tier = 3 if right.startswith(PHRASE_HEADS) else 4
            label = 'phrase boundary'
        else:
            continue
        result[index] = (tier, label)
    return (tokens, result)

def plan(text, metrics):
    if re.fullmatch('[「『]?…+[」』]?', text) and (not metrics.fits(text)):
        opening = text[0] if text[0] in OPENING else ''
        closing = text[-1] if text[-1] in CLOSING else ''
        marks = text[len(opening):len(text) - len(closing) if closing else len(text)]
        lines, reasons = ([], [])
        while marks:
            if metrics.fits(opening + marks + closing):
                lines.append(opening + marks + closing)
                break
            count = max((i for i in range(2, len(marks), 2) if metrics.fits(opening + marks[:i])))
            lines.append(opening + marks[:count])
            reasons.append({'offset': sum(map(len, lines)), 'tier': 2, 'reason': 'reviewed paired silence ellipsis group'})
            opening, marks = ('', marks[count:])
        assert ''.join(lines) == text and len(lines) <= MAX_ROWS
        return (lines, reasons)
    tokens, cuts = boundaries(text)
    n = len(tokens)
    if visible_length(text) <= 15 and metrics.fits(text):
        return ([text], [])
    fit_whole = metrics.fits(text)
    optional = {i: reason for i, reason in cuts.items() if reason[0] <= 1 and visible_length(''.join(tokens[:i])) >= 6 and (visible_length(''.join(tokens[i:])) >= 6)}
    if fit_whole and (not optional):
        return ([text], [])
    eligible = optional if fit_whole else cuts
    solutions = []
    for row_count in (2, 3):
        for positions in itertools.combinations(eligible, row_count - 1):
            edges = (0,) + positions + (n,)
            rows = [''.join(tokens[a:b]) for a, b in zip(edges, edges[1:])]
            if any((not metrics.fits(row) for row in rows)):
                continue
            short = sum((visible_length(row) < 4 for row in rows))
            if fit_whole and short:
                continue
            reasons = [eligible[i] for i in positions]
            key = (short, sum((t >= 3 for t, _ in reasons)), sum((t == 2 for t, _ in reasons)), sum((t == 1 for t, _ in reasons)), row_count, sum((t for t, _ in reasons)), tuple((-i for i in positions)))
            solutions.append((key, rows, [{'offset': sum((len(s) for s in tokens[:i])), 'tier': eligible[i][0], 'reason': eligible[i][1]} for i in positions]))
        if fit_whole and solutions:
            break
    if not solutions:
        raise ValueError(('No safe plan', text))
    _, rows, reasons = min(solutions, key=lambda item: item[0])
    assert ''.join(rows) == text and len(rows) <= MAX_ROWS
    return (rows, reasons)

def main():
    g = geometry()
    save(WORK / 'layout_geometry.json', g)
    save(REPORT / '原生排版尺寸证据.json', g)
    metrics = Metrics()
    rows = load(WORK / 'text_inventory.json')
    result, forced, diagnostics = ([], [], Counter())
    cache = {}
    failures = []
    for row in rows:
        if row['baseline']['kind'] != 'dialogue':
            continue
        text = row['baseline']['text']
        try:
            if text not in cache:
                cache[text] = plan(text, metrics)
            planned, reasons = cache[text]
        except ValueError:
            failures.append({'script': row['script'], 'ordinal': row['ordinal'], 'text': text})
            continue
        record = {'script': row['script'], 'ordinal': row['ordinal'], 'text': text, 'lines': planned, 'cuts': reasons, 'default_widths': [metrics.width(s) for s in planned], 'five_character_name_widths': [metrics.width(s, '田田田田田') for s in planned]}
        result.append(record)
        diagnostics[f'rows_{len(planned)}'] += 1
        diagnostics['changed'] += len(row['baseline']['lines']) != len(planned) or row['baseline']['lines'] != planned
        for reason in reasons:
            diagnostics[reason['reason']] += 1
        if any((r['tier'] >= 2 for r in reasons)) or (any((visible_length(s) < 4 for s in planned)) and len(planned) > 1):
            forced.append(record)
    save(WORK / 'layout_plan.json', result)
    save(WORK / 'layout_phrase_review.json', forced)
    save(WORK / 'layout_failures.json', failures)
    save(REPORT / '软换行规划初检.json', {'counts': dict(diagnostics), 'pending': len(failures), 'phrase_ellipsis_short_review': len(forced), 'balanced_line_objective': False, 'text_unchanged': True, 'runtime_tested': False})
    print('COUNTS', dict(diagnostics), 'FAILURES', failures, 'REVIEW', len(forced))
    for r in forced[:70]:
        print(r['script'], r['ordinal'], repr(r['lines']), r['cuts'])
    progress(f'全量软换行初排{len(result):,}条对白，{len(forced):,}条短语/省略号/短行候选待复核，{len(failures)}条待处理；去除软换行后文字保持原样。')
if __name__ == '__main__':
    main()
