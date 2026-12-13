# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""恋は校則に縛られない！（PSP）—— USRDIR/DATA/sc.cpk → 全文本。

命令集（≥0xFF00，本作实测）：
  FFF0 <style><NAME>   说话人名札（run 首码为样式符）→ 整段丢弃（§0 不加说话人前缀）
  FFFF <TEXT>          正文框开始（＝一次点击）；空 run 为占位框
  FFFE <TEXT>          同框内换行（合并，去行首全角空格）
  FFFB                 消息分隔
  FFFD                 框结束
  FFE6 / FFE7          主角 姓 / 名 占位（名札区内丢弃；正文内 inline 填默认名）
  其余 0xFFxx          语音 id / 坐标 / 图标等参数 → 丢弃

选项：与正文同流（连续 FFFF），每个选项自带首码 < 0x20 的 ID/装饰前缀，剥掉即得文本。

用法：python tools/koishiba_run.py <sc.cpk> <out.txt>
"""
import os
import re
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cpk import CPK
from _lib.koishiba_charset import decode, NAME_SURNAME, NAME_GIVEN
C_NAME, C_BOX, C_BR = (65520, 65535, 65534)
C_SEP, C_END = (65531, 65533)
C_SURNAME, C_GIVEN = (65510, 65511)
TEXT_CMDS = {65423}

def toks(data):
    n = len(data) // 2
    vals = struct.unpack_from('<%dH' % n, data, 0)
    out = []
    cur, run = (0, [])
    for v in vals:
        if v >= 65280:
            out.append((cur, run))
            cur, run = (v, [])
        else:
            run.append(v)
    out.append((cur, run))
    return out

def strip_lead_codes(ws):
    i = 0
    while i < len(ws) and ws[i] < 32:
        i += 1
    return ws[i:]

def render(items):
    s = []
    first = True
    for kind, val in items:
        if kind == 'n':
            s.append(val)
            continue
        t = decode(strip_lead_codes(val) if first else val)
        if not first:
            t = t.lstrip('\u3000')
        first = False
        s.append(t)
    return ''.join(s).strip()

def extract_entry(data):
    boxes = []
    cur = None
    in_name = False
    for cmd, ws in toks(data):
        if cmd == C_NAME:
            in_name = True
            continue
        if cmd == C_BOX:
            if cur is not None:
                boxes.append(cur)
            cur = [('t', ws)]
            in_name = False
            continue
        if cmd in (C_SEP, C_END):
            if cur is not None:
                boxes.append(cur)
            cur = None
            in_name = False
            continue
        if in_name or cur is None:
            continue
        if cmd == C_BR:
            cur.append(('t', ws))
        elif cmd in TEXT_CMDS:
            cur.append(('t', ws))
        elif cmd == C_SURNAME:
            cur.append(('n', NAME_SURNAME))
            if ws:
                cur.append(('t', ws))
        elif cmd == C_GIVEN:
            cur.append(('n', NAME_GIVEN))
            if ws:
                cur.append(('t', ws))
    if cur is not None:
        boxes.append(cur)
    return boxes
DROP_LINE = re.compile('\\u3014\\u672a\\u89e3\\u6790\\u3015|\\uffe3{2,}|[\\u2261\\u2225\\u2282\\u2234\\u221e]')
SYS_LINE = re.compile('\\u30b9\\u30ad\\u30c3\\u30d7\\u3057\\u307e\\u3059\\u304b|^\\u4ee5\\u4e0a\\u3067\\u30c1\\u30e5\\u30fc\\u30c8\\u30ea\\u30a2\\u30eb|^\\u30d2\\u30f3\\u30c8\\u306f|\\u30c1\\u30e5\\u30fc\\u30c8\\u30ea\\u30a2\\u30eb\\u3092\\u898b\\u307e\\u3059\\u304b|\\u3069\\u306e\\u30ad\\u30e3\\u30e9\\u30af\\u30bf\\u30fc\\u306e\\u30a4\\u30d9\\u30f3\\u30c8')
FRAME_CLOSE = '〕】》〉〗'
FRAME_ANY = '〔〕【】《》［］〈〉＋－＜＞'
OPT_ICON = FRAME_ANY + FRAME_CLOSE + '≠♂｛｜”‘～＜；：゜？｀¨´＾￣＿ヽヾゝゞ〃仝〆〇ー、。，．・'
HAS_WORD = re.compile('[\\u3041-\\u3096\\u30a1-\\u30f6\\u4e00-\\u9fff\\uff10-\\uff5a0-9A-Za-z]')
START_WORD = re.compile('^[\\u3041-\\u3096\\u30a1-\\u30f6\\u4e00-\\u9fff\\uff10-\\uff5a0-9A-Za-z\\u300c\\u300e\\uff08]')

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    c = CPK(src)
    entries = sorted([e for e in c.entries if e['name'] and e['name'].isdigit()], key=lambda e: int(e['name']))
    lines = []
    for e in entries:
        for parts in extract_entry(c.raw(e)):
            s = render(parts)
            if not s:
                continue
            while len(s) > 1 and s[0] in OPT_ICON and START_WORD.match(s[1:]):
                s = s[1:]
            if len(s) > 1 and s[0] == '『' and ('』' not in s):
                s = s[1:]
            if DROP_LINE.search(s) or SYS_LINE.search(s):
                continue
            if any((57344 <= ord(ch) <= 63743 for ch in s)):
                continue
            if not HAS_WORD.search(s) and len(s) <= 4 and (not (s.startswith('「') and s.endswith('」'))):
                continue
            lines.append(s)
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('entries', len(entries), 'lines', len(lines), '->', dst)
if __name__ == '__main__':
    main()
