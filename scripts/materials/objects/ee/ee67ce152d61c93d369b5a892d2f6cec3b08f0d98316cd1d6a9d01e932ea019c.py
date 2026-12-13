"""Semantic soft breaks against this build's verified native frame/advances."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a131aa2870 as _ptp_config
from collections import Counter, defaultdict
from functools import lru_cache
import json
import re
import jieba
import jieba.posseg as pseg
from project import *
SOFT = '\\n'
HARD = '\\c'
NORMAL_WIDTH = 870
MAX_ROWS = 6
CLOSE = set('，。！？、；：」』）》】〕〉）］｝…,.!?;:)]}％”’')
OPEN = set('「『（《【〔〈［｛({[“‘')
PREFERRED = set('。，,')
OTHER = set('！？!?；;：:、')
NAMES = ['冬浦', '神乐坂', '神乐坂响', '望月', '望月理也', '猪口', '猪口涉', '榛名', '榛名望', '深海', '深海尊人', '诺亚', '红霞市', '红华楼', '红霞青年团', '月之畔', '阿染', '阿冴', '藤堂树', '藤堂雅', '藤堂兄弟', '藤堂吴服', '琉璃子小姐', '神乐坂先生', '榛名望先生', '白无垢', '伴手礼', '凛花祭', '喘不过气来', '跑一趟', '想起来', '包好', '一干二净', '大井川护', '大井川']
for word in NAMES:
    jieba.add_word(word, freq=1000000)
REVIEWED_ATOMICS = _ptp_config.value('text_data_7e8b0b8212').strip().split()
REVIEWED_ATOMICS = [part for line in REVIEWED_ATOMICS for part in line.split('|') if part]
ATOMIC_TERMS = re.compile('|'.join(map(re.escape, sorted(set(NAMES + REVIEWED_ATOMICS), key=len, reverse=True))))

def flatten(text):
    return text.replace(SOFT, '')

def tokens(text):
    out = []
    at = 0
    while at < len(text):
        if text.startswith('%s', at):
            end = at + 2
            while text.startswith('%s', end):
                end += 2
            value = text[at:end]
            out.append((at, end, value, 148 * value.count('%s'), 38))
        elif text.startswith(('@r', '@0'), at) or text.startswith('\\', at):
            end = at + 2
            out.append((at, end, text[at:end], 0, 0))
        elif text.startswith('{{', at):
            end = text.index('}}', at) + 2
            out.append((at, end, text[at:end], 148, 38))
        else:
            end = at + 1
            value = text[at:end]
            out.append((at, end, value, 18 if value.isascii() else 37, 19 if value.isascii() else 38))
        at = end
    return out

def row_width(text):
    items = tokens(text)
    pen = 0
    extent = 0
    for _, _, _, advance, quad in items:
        if not advance:
            continue
        extent = max(extent, pen + advance + (quad - (18 if quad == 19 else 37)))
        pen += advance
    return max(pen, extent)

@lru_cache(maxsize=40000)
def boundary_plan(text):
    items = tokens(text)
    visible = []
    offsets = []
    forbidden = set()
    for begin, end, value, advance, quad in items:
        if advance:
            visible.append(value)
            offsets.extend(range(begin, end))
        else:
            forbidden.add(begin)
            forbidden.add(end)
    atomics = ['@r.*?@0', '(?:%s)+(?:女士|先生|小姐|妹妹|哥哥|姐姐|弟弟|姑娘|大人|小姐姐)?', '[A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+(?:[.．：:][0-9０-９]+)*', '[…—―～]{2,}', '\\{\\{[^{}]+\\}\\}', '「[^「」]{0,12}」|『[^『』]{0,12}』|"[^"]{0,12}"|“[^“”]{0,12}”', ATOMIC_TERMS]
    for pattern in atomics:
        for match in re.finditer(pattern, text):
            if row_width(match[0]) > NORMAL_WIDTH:
                continue
            forbidden.update(range(match.start() + 1, match.end()))
    lexical = set()
    for match in re.finditer('[^@%\\\\]+', text):
        cursor = match.start()
        parts = list(pseg.cut(match[0]))
        for index, part in enumerate(parts[:-1]):
            cursor += len(part.word)
            next_part = parts[index + 1]
            if next_part.word[:1] in set('的地得了着过吗呢吧啊呀哦嘛么们性化者'):
                continue
            if part.word in {'不', '没', '没有', '别', '被', '把', '给', '对', '向', '从', '跟', '和', '与', '及', '或', '是', '很', '更', '最', '也', '还', '都', '才', '就', '正', '正在', '已经', '一定', '因为', '如果', '虽然', '但是', '所以', '这个', '那个', '这些', '那些'}:
                continue
            if part.flag in {'p', 'c', 'u', 'uj', 'ul', 'uz', 'm', 'q'}:
                continue
            lexical.add(cursor)
    cuts = {}
    for begin, end, value, advance, quad in items:
        if end == len(text) or end in forbidden or (not advance):
            continue
        left, right = (text[:end], text[end:])
        if not right or right[0] in CLOSE or left[-1] in OPEN:
            continue
        if right.startswith(('@0', '@r')) or left.endswith('@r'):
            continue
        if right.startswith('"') and left.count('"') % 2 == 1 or (left.endswith('"') and left.count('"') % 2 == 1):
            continue
        if left[-1] in PREFERRED:
            cuts[end] = 'preferred punctuation'
        elif left[-1] in OTHER:
            cuts[end] = 'other punctuation'
        elif left[-1] in '…—―' or right[0] in '…—―':
            if re.search('[。！？][…—―]+$', left):
                cuts[end] = 'other punctuation'
            elif left[-1] in '…—―' and right[0] not in '…—―':
                cuts[end] = 'special pause candidate'
            else:
                continue
        elif end in lexical:
            cuts[end] = 'phrase candidate'
    return cuts

def reflow_page(text, width=NORMAL_WIDTH):
    flat = flatten(text)
    if not flat:
        return (text, [])
    cuts = boundary_plan(flat)
    output = []
    chosen = []
    start = 0
    while start < len(flat):
        rest = flat[start:]
        fits = row_width(rest) <= width
        eligible = [(at, tier) for at, tier in cuts.items() if at > start and row_width(flat[start:at]) <= width]
        if fits:
            punct = [(at, tier) for at, tier in eligible if tier == 'preferred punctuation' and len(re.sub('@r|@0|%s|\\\\[a-z]', '', flat[start:at])) >= 10 and (len(re.sub('@r|@0|%s|\\\\[a-z]', '', flat[at:])) >= 7)]
            if len(rest) > 15 and punct and (row_width(rest) >= 19 * 37) and (len(output) < MAX_ROWS - 1):
                at, tier = punct[0]
            else:
                output.append(rest)
                break
        else:
            available = [(at, tier) for at, tier in eligible if row_width(flat[start:at]) >= 5 * 37]
            if not available:
                available = eligible
            if not available:
                raise ValueError(('No safe phrase boundary', flat, start, width))
            rank = {'preferred punctuation': 0, 'other punctuation': 1, 'special pause candidate': 2, 'phrase candidate': 3}
            best_rank = min((rank[tier] for at, tier in available))
            at, tier = max(((at, tier) for at, tier in available if rank[tier] == best_rank))
        output.append(flat[start:at])
        chosen.append({'offset': at, 'tier': tier, 'left': flat[max(start, at - 16):at], 'right': flat[at:at + 16]})
        start = at
    result = SOFT.join(output)
    assert flatten(result) == flat
    assert all((row_width(row) <= width for row in output)), (text, result)
    return (result, chosen)
