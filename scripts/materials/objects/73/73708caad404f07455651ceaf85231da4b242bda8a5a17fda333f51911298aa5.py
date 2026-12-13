# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import struct, sys, os, re

def _valid(lead_range, trail_range):
    out = []
    for lead in lead_range:
        for trail in trail_range:
            try:
                ch = bytes([lead, trail]).decode('cp932')
                if len(ch) == 1:
                    out.append(ch)
            except Exception:
                pass
    return out
TRAIL = list(range(64, 127)) + list(range(128, 253))
_L = []
for _lead in list(range(129, 160)) + list(range(224, 252)):
    for _trail in TRAIL:
        try:
            _ch = bytes([_lead, _trail]).decode('cp932')
            if len(_ch) == 1:
                _L.append(_ch)
        except Exception:
            pass
SYMS = _valid([129], TRAIL)
HIRA = _valid([130], list(range(159, 242)))
KATA = _valid([131], TRAIL)
SYM_BASE, HIRA_BASE, KATA_BASE = (0, 208, 291)
NAME_SEI = '桐原'
NAME_MEI = '珠美'
_K = []
for lead in list(range(129, 160)) + list(range(224, 252)):
    for trail in TRAIL:
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1 and '一' <= ch <= '鿿':
                _K.append(ch)
        except Exception:
            pass
KANJI = _K
KANJI_BASE = 490
_LV2_FIX = {0: '―', 1: '菫', 2: '枷', 3: '奢', 4: '睨', 5: '璧', 6: '凛', 7: '舐', 8: '囁', 9: '頷', 10: '儚', 11: '杞', 12: '鬱', 13: '嘲', 14: '呟', 15: '騙', 16: '踪', 17: '宥', 18: '唸', 19: '嗚', 20: '蕾', 21: '訝', 22: '嘔', 23: '霹', 24: '靂', 25: '絆', 26: '罠', 27: '揉', 28: '埃', 29: '躊', 30: '躇', 32: '拗', 33: '腑', 34: '痺', 35: '眩', 36: '暈', 37: '嘆', 38: '諍', 39: '几', 40: '柩', 41: '遥', 42: '審', 44: '綺', 45: '嗅', 48: '淹', 50: '佇', 52: '痙', 53: '攣', 54: '轢', 55: '曖', 56: '琥', 57: '珀', 58: '傲', 59: '梳', 60: '辟', 61: '躾', 65: '覗'}
for _slot, _ch in _LV2_FIX.items():
    _L[3572 + _slot] = _ch
_unknown = {}

def decode(code):
    if code >= 61440 or code == 16:
        return None
    if code == 0:
        return ''
    if code <= 207:
        i = code
    elif code <= 489:
        i = code + 1
    else:
        i = code + 116
    if 0 <= i < len(_L):
        return _L[i]
    _unknown[code] = _unknown.get(code, 0) + 1
    return None
_SYM_SNAPSHOT = list(_L)
for _k in range(146, 207 + 1):
    _L[_k] = _SYM_SNAPSHOT[_k + 1]
_KANA = re.compile('[\u3040-ヿ一-鿿々〆]')

def parse_boxes(data):
    """返回 (lines, unknown)。一条记录 = 一个文本框 = 一次点击。

    记录 = `FFF0 … ` 到下一个 `FFF0` 之间。记录内：
      * 首个 `FFFF` = 正文起点；其前为说话人名（按规范略去，不写入正文）。
      * `FFFE` = 框内换行 → 合并（不换行输出）。
      * `FFFE` 后继为 `FFFB`/`FFFD` = 记录终止标记（每条记录恰好一个）。
    控制码（>=0xF000）与参数分隔码 0x0010 跳过。"""
    n = len(data) // 2
    v = list(struct.unpack_from('<%dH' % n, data, 0))
    starts = [i for i, c in enumerate(v) if c == 65520]
    lines = []
    for ri, a in enumerate(starts):
        b = starts[ri + 1] if ri + 1 < len(starts) else n
        j = -1
        for i in range(a, b):
            if v[i] == 65535:
                j = i
                break
        if j < 0:
            continue
        buf = []
        i = j + 1
        while i < b:
            c = v[i]
            if c == 65534:
                nx = v[i + 1] if i + 1 < b else 0
                if nx in (65531, 65533):
                    break
                i += 1
                continue
            if c == 65510:
                buf.append(NAME_SEI)
                i += 1
                continue
            if c == 65511:
                buf.append(NAME_MEI)
                i += 1
                continue
            if c >= 61440 or c == 16:
                i += 1
                continue
            ch = decode(c)
            if ch:
                buf.append(ch)
            i += 1
        t = ''.join(buf)
        if t.strip():
            lines.append(t)
    return (lines, _unknown)

def extract(paths):
    out = []
    for p in paths:
        d = open(p, 'rb').read()
        ls, _ = parse_boxes(d)
        out.extend(ls)
    return out
