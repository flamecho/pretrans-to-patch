"""Semantic line choices under verified 850-unit ADV width; wording immutable."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from functools import lru_cache
import collections
import hashlib
import json
import logging
import re
import jieba
from fontTools.ttLib import TTFont
from audit_surfaces import dump, progress
from csr_native import WORK
FONT = WORK.parent / 'resources/fonts/Akuyaku-SourceHanSans-2.005R-20261205/SourceHanSansSC-Regular.otf'
F = TTFont(FONT)
CMAP = F.getBestCmap()
METRICS = F['hmtx'].metrics
EM = F['head'].unitsPerEm
MAX_WIDTH = 850
OPEN = set('「『（【《〈〔“‘([{')
CLOSE = set('，。！？、；：」』）】》〉〕”’)]}!?,.;:%％')
PRIMARY = set('，。！？!?')
SECONDARY = set('、；：;:')
REVIEWED_ANCHORS = _ptp_config.value('reviewed_anchors_f02b4fbb7a')
jieba.setLogLevel(logging.ERROR)
for word in ('蒂亚拉萝兹', '蒂亚拉', '阿克亚史迪德', '阿克亚', '哈尔特奈兹', '亚嘉莉', '艾西拉', '齐兹', '库利鲁', '帕露', '菲莉涅', '艾略特', '克拉门提尔', '拉比斯拉兹里', '拉碧丝', '玛琳福雷斯特', '反派千金', '王太子', '妖精王', '海之妖精', '森之妖精', '空之妖精', '殿下', '大人', '神圣祈祷', '未婚妻', '未婚夫'):
    jieba.add_word(word, 1000000)

def width(text, size=32):
    return sum((round(METRICS[CMAP[ord(c)]][0] * size / EM) for c in text))

def boundaries(text):
    result = {0: ('start', 0), len(text): ('end', 0)}
    for token, start, end in jieba.tokenize(text, HMM=False):
        result[end] = ('phrase', 45)
    for i in range(1, len(text)):
        a, b = (text[i - 1], text[i])
        if a in PRIMARY:
            result[i] = ('sentence_or_comma', 0)
        elif a in SECONDARY or a in '」』）》〉”':
            result[i] = ('other_punctuation', 12)
        elif a in '…―—─' and b not in '…―—─':
            if b not in CLOSE:
                result[i] = ('ellipsis_dash_context', 24)
        if b in CLOSE or b in '…―—─' or a in OPEN or (a in '…―—─' and b in '…―—─'):
            result.pop(i, None)
        if result.get(i, ('', 0))[0] == 'phrase':
            if b in '的地得了着过吗吧呢呀嘛们' or a in '的地得把被将和与或向从为及之这那每某对而所并共趁':
                result.pop(i, None)
    for m in re.finditer(_ptp_config.value('text_data_ee3a953a1a'), text):
        for i in range(m.start() + 1, m.end()):
            result.pop(i, None)
    return result

def arrange(text, named=False, mono=False, narration=False, choice=False, anchors=()):
    max_lines = 14 if narration else 2 if choice else 3
    size = 30 if choice else 32
    limit = 660 if choice else MAX_WIDTH
    left, right = ('（', '）') if mono else ('「', '」')
    if not named:
        left = right = ''
    advances = [0]
    for c in text:
        advances.append(advances[-1] + width(c, size))

    def line_width(a, b):
        return advances[b] - advances[a] + width(left if a == 0 else '', size) + width(right if b == len(text) else '', size)
    if not text:
        return {'payload': '', 'lines': [''], 'max_width': 0, 'breaks': []}
    options = boundaries(text)
    required = []
    cursor = 0
    for anchor in anchors:
        end = text.index(anchor, cursor) + len(anchor)
        cursor = end
        assert end < len(text), (anchor, text)
        options[end] = ('reviewed_phrase', 0)
        required.append(end)
    points = sorted(options)

    @lru_cache(None)
    def solve(a, used):
        candidates = []
        for b in points:
            if b <= a:
                continue
            if any((a < c < b for c in required)):
                continue
            w = line_width(a, b)
            if w > limit:
                break
            if b < len(text) and used + 1 >= max_lines:
                continue
            length = b - a
            if length < 4 and b < len(text):
                continue
            if b == len(text):
                cost = max(0, 7 - length) ** 2 * 10 if used else 0
                candidates.append((cost, [(a, b)], []))
            else:
                tail = solve(b, used + 1)
                if tail is None:
                    continue
                kind, penalty = options[b]
                short_cost = max(0, 7 - length) ** 2 * 5
                if kind == 'phrase':
                    short_cost += (MAX_WIDTH - w) / MAX_WIDTH * 3
                candidates.append((tail[0] + penalty + 10 + short_cost, [(a, b)] + tail[1], [(b, kind)] + tail[2]))
        return min(candidates, key=lambda x: x[0]) if candidates else None
    best = solve(0, 0)
    if best is None:
        raise ValueError(f'No semantic layout within {max_lines} lines: {text}')
    spans = best[1]
    cuts = best[2]
    if len(spans) == 1 and len(text) > 15 and (not choice):
        suitable = [i for i, (kind, _) in options.items() if kind == 'sentence_or_comma' and 6 <= i <= len(text) - 6 and (line_width(0, i) <= limit) and (line_width(i, len(text)) <= limit)]
        if suitable:
            cut = min(suitable, key=lambda i: (0 if text[i - 1] in '。！？!?' else 1, max(0, 8 - min(i, len(text) - i)), abs(len(text) - 2 * i)))
            spans = [(0, cut), (cut, len(text))]
            cuts = [(cut, 'optional_sentence_or_comma')]
    lines = [text[a:b] for a, b in spans]
    payload = '\x01'.join(lines)
    assert payload.replace('\x01', '') == text
    assert all((not ln or ln[0] not in CLOSE for ln in lines[1:]))
    assert all((not ln or ln[-1] not in OPEN for ln in lines[:-1]))
    widths = [line_width(a, b) for a, b in spans]
    assert max(widths) <= limit and len(lines) <= max_lines
    return {'payload': payload, 'lines': lines, 'line_widths': widths, 'max_width': max(widths), 'breaks': cuts, 'review_trigger': len(text) > 15, 'max_lines': max_lines}

def main():
    rows = json.loads((WORK / 'frozen_story.json').read_text(encoding='utf-8'))
    out = []
    for r in rows:
        result = arrange(r['target'], named=r['name_id'] not in (None, 0, 97, 98), mono=r['op'] == [6, 3], narration=r['name_id'] == 98, choice=r['op'][0] == 4, anchors=REVIEWED_ANCHORS.get((r['file'][3:6], r['index']), ()))
        out.append({'file': r['file'], 'index': r['index'], 'target': r['target'], 'name_id': r['name_id'], 'op': r['op'], **result})
    dump('story_layout.json', out)
    risky = [r for r in out if any((kind in ('phrase', 'ellipsis_dash_context') for _, kind in r['breaks']))]
    dump('layout_phrase_review.json', risky)
    stats = {'records': len(out), 'reviewed_over_15': sum((r['review_trigger'] for r in out)), 'line_counts': dict(collections.Counter((len(r['lines']) for r in out))), 'break_types': dict(collections.Counter((kind for r in out for _, kind in r['breaks']))), 'max_width': max((r['max_width'] for r in out)), 'body_text_identical': True, 'source_normal_box': [850, 150], 'source_narration_box': [850, 620], 'source_font_size': 32, 'choice_width': 660, 'choice_evidence': 'Text stretches across SelectBtn width820 with sizeDelta.x=-160; font30', 'max_lines': {'ordinary': 3, 'narration': 14, 'choice': 2}, 'native_evidence': {'width_shrink_function': 'AdvRun.<talkRun>d__195.MoveNext @ 0x13DAA30; preferredWidth threshold850 and native fontSize setters', 'normal_window': 'AdvRun name0 uses window0/MainText; name98 uses window2/NarrationText; all other names normal named window', 'native_font_metadata': 'Font size16, lineSpacing32; body size32, spacing0.7 => imported pitch44.8; source placeholder3/14 rows corroborates conservative native budgets', 'soft_break': 'getText byte01 appends native LF; original U+3000 indentation is explicit source payload, not automatically inserted. No new click/page record'}, 'font_sha256': hashlib.sha256(FONT.read_bytes()).hexdigest(), 'runtime_tested': False}
    dump('layout_summary.json', stats)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print('manual phrase rows', len(risky))
    for r in risky[:45]:
        print(r['file'], r['index'], ' / '.join(r['lines']))
    progress(f"{_ptp_config.value('text_data_7d499e1d59')}{len(risky)}条。")
if __name__ == '__main__':
    main()
