"""Punctuation-led layout at the verified native font advance; no balance score."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_11c317c3c7 as _ptp_config
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).parent / 'dependencies'), _ptp_config.value('input_1b5072e4dd'), _ptp_config.value('input_d55f1bd8e7')]
from collections import Counter, defaultdict
from functools import lru_cache
import json
import re
import jieba
import jieba.posseg as posseg
from inventory_text import WORK, REPORT, fields, layout, u, CONTROL
from page_inventory import pages
from bws_ffu_font import read_uf, utf8key
from mouju_memo import value, records, TABLES
TOKEN = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|!\\[\\d+\\]|!e(?![A-Za-z])|\\*\\*|…+|[—─]+|[A-Za-z0-9]+|[\\s\\S]')
OPEN = '「『【《（〔〈“‘([{'
CLOSE = '，。！？；：、」』】》）〕〉”’)]},.!?;:…—'
FONT = read_uf((WORK / 'final/fonts/msgfont.ffu').read_bytes())
WORDS = {'阿尔弗雷德', '西尔维奥', '卡特莱亚', '法扎恩', '萨尔迪内', '罗泽莱特城', '蒂亚娜', '卢西亚', '埃里克', '迪尔克', '弗兰茨', '巴尔塔扎尔', '贝恩德', '金巴尔特森林', '一会儿', '没想到', '不知道', '不由得', '说不定', '与此同时', '无论如何', '一模一样', '迫不及待'}
WORDS.update({'马蒂亚斯', '马蒂亚', '克劳斯', '安格莉卡', '奥斯特魏斯城', '海德里希家', '卡斯帕尔', '王立学园', '王立图书馆', '一起', '一下', '一场', '一个', '小时', '三小时', '时间', '做得到', '找出来', '看不见', '没什么', '不可能', '来龙去脉', '一喜一忧', '不由自主', '恢复标准体型', '太迟了'})
for archive, (member, *_) in TABLES.items():
    data = (WORK / 'baseline/members' / archive / member).read_bytes()
    stride = 222 if archive == 'GAME_01.cpk' else 166
    for at in records(data, stride, int.from_bytes(data[:4], 'little')):
        WORDS.add(value(data, at + 4, 68 if archive == 'GAME_01.cpk' else 40))
for word in WORDS:
    if len(word) > 1:
        jieba.add_word(word, freq=1000000)
from mouju_display_translations import ACTORS
WORDS.update(ACTORS.values())
WORDS.update({'奥斯特维思城', '奥斯特维斯城', '德雷塞尔家', '迪特里希', '费迪南德', '贝琳达', '冷杉树', '城下町', '权力斗争', '侧妃', '被惊到', '迷昏头', '亲弟弟', '亲哥哥', '缓冲时间', '教皇陛下', '王子殿下', '绝世美男子'})
WORDS.update({'关键位置', '迪尔克殿下', '皇帝之位', '王位继承权争夺', '连人带船', '该不会', '大手挥着', '天真玩耍', '不自在', '罗吉娜', '哪能', '画出了', '四位妃子', '连胜九十九场', '快马赶往', '萨尔迪内王立学园'})
WORDS.update({'看一眼', '两位妃子', '第三王妃', '朝我们头顶', '拿起了'})
for word in WORDS:
    if len(word) > 1:
        jieba.add_word(word, freq=1000000)

def measure(text):
    text = re.sub('#Name\\[[12]\\]', '国' * 6, text)
    text = text.replace('**', '国' * 6)
    text = CONTROL.sub('', text)
    return sum((FONT.glyphs[FONT.mapping[utf8key(c)]][0] * 39 / 106 for c in text))

@lru_cache(maxsize=8192)
def ink_right(char):
    width, height, pixels = FONT.glyphs[FONT.mapping[utf8key(char)]]
    stride = (width + 7) // 8 * 8
    alpha = [FONT.prefix[8 + 4 * i + 3] for i in range(16)]
    right = 0
    for i, value in enumerate(pixels):
        for offset, index in ((0, value >> 4), (1, value & 15)):
            x = (2 * i + offset) % stride
            if x < width and alpha[index]:
                right = max(right, x + 1)
    return right * 39 / 106

def measure_ink(text):
    text = re.sub('#Name\\[[12]\\]', '国' * 6, text).replace('**', '国' * 6)
    text = CONTROL.sub('', text)
    x = 0.0
    right = 0.0
    for char in text:
        right = max(right, x + ink_right(char))
        x += measure(char)
    return right

def split_text(text, width, rows, byte_capacity=None, review_relaxed=False):
    tokens = TOKEN.findall(text)
    assert ''.join(tokens) == text
    visible = []
    raw_ends = []
    advances = [0.0]
    extents = []
    rawchars = 0
    vchars = 0
    for token in tokens:
        rawchars += len(token)
        shown = '' if CONTROL.fullmatch(token) else token
        if token.startswith('#Name['):
            shown = '国' * 6
        if token == '**':
            shown = '国' * 6
        visible.append(shown)
        vchars += len(shown)
        raw_ends.append(rawchars)
        extents.append(advances[-1] + measure_ink(token) if shown else float('-inf'))
        advances.append(advances[-1] + measure(token))
    plain = ''.join(visible)
    word_ends = set()
    p = 0
    tags = []
    for word, tag in posseg.cut(plain, HMM=False):
        tags.append((p, p + len(word), word, tag))
        p += len(word)
        word_ends.add(p)
    vends = []
    p = 0
    for s in visible:
        p += len(s)
        vends.append(p)
    candidates = {0: -1, len(tokens): -1}
    protected = []
    for term in WORDS:
        for m in re.finditer(re.escape(term), plain):
            protected.append((m.start(), m.end()))
    for m in re.finditer('【[^】]{1,15}】|《[^》]{1,15}》|[0-9０-９一二三四五六七八九十百两]+(?:个|小时|分钟|年|月|天|次|位|名)', plain):
        protected.append((m.start(), m.end()))
    for i in range(1, len(tokens)):
        if not visible[i - 1]:
            continue
        left = ''.join(visible[:i])
        right = ''.join(visible[i:])
        if not right or left[-1] in OPEN or right[0] in CLOSE or right[0].isspace():
            continue
        pos = vends[i - 1]
        if any((a < pos < b for a, b in protected)):
            continue
        rawpos = raw_ends[i - 1]
        if any((a < rawpos < b for a, b in style_spans(text))):
            continue
        if left[-1] in '。！？!?':
            tier = 0
        elif left[-1] in '，,':
            tier = 1
        elif left[-1] in '；：、;:':
            tier = 2
        elif left.endswith(('……', '——')):
            tier = 3
        elif pos in word_ends and right[0] not in '的了着过们吧呢嘛呀啊哦么些' and (left[-1] not in '的不没很和与把被让给比从向对将才就正最更仍也都又还而及或于每这那其某所之着了过一两几我你他她它叫往为以在像当能已多亲') and (not re.search('(?:已经|即使|仿佛|好像|一定|为了|因为|由于|之前|之后|那种|这种|这个|那个|所有|全部|两个|三个|四个|好不好|殿下|陛下)$', left)):
            tier = 4
        elif review_relaxed and pos in word_ends:
            tier = 5
        else:
            continue
        candidates[i] = tier
    ends = sorted(candidates)
    count = len(tokens)
    prefix = [0]
    for token in tokens:
        prefix.append(prefix[-1] + len(token.encode('utf-8')))

    @lru_cache(maxsize=None)
    def solve(start, remaining):
        if start == count:
            return ((0, 0, 0, 0, 0, 0, 0), ())
        best = None
        for end in ends:
            if end <= start:
                continue
            if advances[end] - advances[start] > width + 40:
                break
            if max(extents[start:end]) - advances[start] > width + 1e-05:
                continue
            if byte_capacity and prefix[end] - prefix[start] >= byte_capacity:
                continue
            if remaining < 1:
                continue
            rest = solve(end, remaining - 1)
            if rest is None:
                continue
            tier = candidates[end]
            chars = sum(map(len, visible[start:end]))
            short = int(chars < 5 and start > 0 and (end < count))
            risk = 0
            if tier == 4:
                cutpos = vends[end - 1]
                before = next((t for t in reversed(tags) if t[1] == cutpos), None)
                after = next((t for t in tags if t[0] == cutpos), None)
                if before and after:
                    ltag, rtag = (before[3], after[3])
                    if ltag.startswith(('n', 'r')) and rtag.startswith(('v', 'd')):
                        risk = 0
                    elif ltag.startswith(('v', 'a', 'd', 'p')) and rtag.startswith(('n', 'v', 'a', 'r')):
                        risk = 3
                    elif ltag.startswith('n') and rtag.startswith('n'):
                        risk = 2
                    else:
                        risk = 1
            cost = (int(tier >= 4), risk + int(tier == 5) * 10, short, int(tier == 3), int(tier == 2), int(tier == 1), 1)
            score = tuple((a + b for a, b in zip(cost, rest[0], strict=True)))
            result = (score, (end, *rest[1]))
            key = (score, tuple((-x for x in result[1])))
            if best is None or key < best[0]:
                best = (key, result)
        return best[1] if best else None
    answer = solve(0, rows)
    if answer is None:
        return (None, [])
    lines = []
    cuts = []
    start = 0
    for end in answer[1]:
        lines.append(''.join(tokens[start:end]))
        if end < count:
            cuts.append({'at': raw_ends[end - 1], 'tier': candidates[end], 'left': ''.join(visible[max(start, end - 14):end]), 'right': ''.join(visible[end:end + 14])})
        start = end
    assert ''.join(lines) == text and all((measure_ink(s) <= width + 1e-05 for s in lines))
    return (lines, cuts)

@lru_cache(maxsize=20000)
def style_spans(text):
    return [(m.start(), m.end()) for m in re.finditer('#Color\\[1\\].*?#Color\\[[07]\\]|!\\[\\d+\\].*?!e', text)]

def main():
    plans = []
    unresolved = []
    stats = Counter()
    fallback = []
    for archive in ('GAME_01.cpk', 'GAME_02.cpk'):
        base = WORK / 'baseline/members' / archive
        for path in base.rglob('*'):
            if not path.is_file():
                continue
            blob = path.read_bytes()
            if not blob.startswith(b'STCM2L'):
                continue
            for group in pages(blob):
                parts = [slot[3] for slot in group['slots']]
                text = ''.join(parts)
                clean = CONTROL.sub('', text)
                if not clean.strip():
                    continue
                stats['checked_groups'] += 1
                body = group['kind'] == 'body_run'
                full = body and group['mode'] == 9
                width = 870.0 if full else 790.8
                row_limit = min(12, len(parts)) if full else 3
                ident = {'archive': archive, 'member': path.relative_to(base).as_posix(), 'kind': group['kind'], 'slots': group['slots'], 'before': parts, 'width': width, 'row_limit': row_limit}
                if re.search('#(?:Pos|PosX|Scale|Size|Font)', text) or any((ord(c) < 32 for c in text)):
                    stats['special_layout_preserved'] += 1
                    unresolved.append({**ident, 'reason': 'position/size or explicit special control; requires separate evaluation'})
                    continue
                leading = 0
                if body:
                    while leading < len(parts) and (not parts[leading]):
                        leading += 1
                lines, cuts = split_text(text, width, row_limit - leading)
                if lines is None and leading:
                    lines, cuts = split_text(text, width, row_limit)
                    if lines is not None:
                        ident['reused_leading_blank_rows'] = leading
                        leading = 0
                if lines is None:
                    unresolved.append({**ident, 'reason': 'no legal width/row partition'})
                    continue
                output = [''] * leading + lines
                if len(output) < len(parts):
                    output += [''] * (len(parts) - len(output))
                ident.update(after=output, cuts=cuts, flat_sha256=__import__('hashlib').sha256(text.encode()).hexdigest())
                assert ''.join(output) == text
                if output != parts:
                    plans.append(ident)
                    stats['changed_groups'] += 1
                    for cut in cuts:
                        stats['cut_tier_' + str(cut['tier'])] += 1
                        if cut['tier'] >= 3:
                            fallback.append({**ident, 'review_cut': cut})
            print(archive, path.name, 'groups', stats['checked_groups'], 'changed', len(plans), 'unresolved', len(unresolved), flush=True) if path.name in ('100', '200', '500', '900') else None
    for name, value in (('layout_plan.json', plans), ('layout_unresolved.json', unresolved), ('layout_fallback_review.json', fallback), ('layout_stats.json', dict(stats))):
        (WORK / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(dict(stats), 'unresolved', len(unresolved), 'fallback', len(fallback), flush=True)
if __name__ == '__main__':
    main()
