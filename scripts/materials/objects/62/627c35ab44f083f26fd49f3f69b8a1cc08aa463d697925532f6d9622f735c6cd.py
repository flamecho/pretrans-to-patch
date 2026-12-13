"""幕末恋華・花柳剣士伝 (PS2 / SLPS_258.18 / Vridge) 本文抽出

容器链路
  ISO9660 -> DATA/SC.AFS            [CRI AFS]
    "AFS\\0" + u32 count(164) + count * {u32 offset, u32 size}（交错表，首项 offset = 数据区）
  条目 = 一个场景脚本（u16 码流）：
    FFF0 <记录号> <说话人名(码)…> FFFF <正文码…> FFFE [0] FFFB <参数块…>
  字符码 = 「有效 SJIS 双字节字符按码位排序的序号」（同 花宵ロマネスク 引擎族）
    code 0x0000..0x00CF -> 索引 code ; 0x00D0..0x01E9 -> code+1 ; >=0x01EA -> code+0x74
  FFFE = 框内换行（合并）；FFFB = 记录终止
  FF4D <1 字(読み索引)> <被注釈語> FF4C = ルビ（読み索引は表示専用 ⇒ 丢弃，被注釈語保留）
  FFE6 = 姓 / FFE7 = 名（默认 桐原 / 珠美，正文内固定给出，无改名画面）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import os
import re
import sys
import collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, _ptp_config.value('input_758ce16ff3'), 'DATA', 'SC.AFS')
OUT = os.path.join(ROOT, '提取结果', '[PS2-JP]幕末恋華・花柳剣士伝.txt')
SKIP_ENTRIES = {102, 104, 114, 118, 119, 120, 121, 163}
NAME_SEI, NAME_MEI = ('桐原', '珠美')
TRAIL = list(range(64, 127)) + list(range(128, 253))

def build_codes():
    L = []
    for lead in list(range(129, 160)) + list(range(224, 252)):
        for tr in TRAIL:
            try:
                ch = bytes([lead, tr]).decode('cp932')
            except Exception:
                continue
            if len(ch) == 1:
                L.append(ch)
    return L
CODES = build_codes()
LV2 = _ptp_config.value('lv2_5b16e9480c')
NOCHAR = '〔未解析〕'

def decode(code):
    if code == 0:
        return ''
    i = code if code <= 207 else code + 1 if code <= 489 else code + 116
    if i in LV2:
        return LV2[i] if LV2[i] else NOCHAR
    return CODES[i] if 0 <= i < len(CODES) else None

def parse_afs(d):
    assert d[:4] == b'AFS\x00'
    n = struct.unpack_from('<I', d, 4)[0]
    return [struct.unpack_from('<II', d, 8 + 8 * i) for i in range(n)]

def entry_lines(b):
    n = len(b) // 2
    v = struct.unpack_from('<%dH' % n, b, 0)
    starts = [i for i, c in enumerate(v) if c == 65520]
    out = []
    for ri, a in enumerate(starts):
        e = starts[ri + 1] if ri + 1 < len(starts) else n
        seg = v[a:e]
        if 65535 not in seg:
            continue
        j = seg.index(65535)
        buf = []
        i = j + 1
        while i < len(seg):
            c = seg[i]
            if c == 65531:
                break
            if c == 65534:
                i += 1
                while i < len(seg) and seg[i] == 0:
                    i += 1
                if i >= len(seg):
                    break
                if seg[i] in (65531, 65533):
                    break
                continue
            if c == 65357:
                i += 2
                continue
            if c == 65356:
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
        out.append(t)
    return out
JUNK = set('□￣¨＇′″※§★☆●○◇◆▲△▼▽■□')
RE_JUNK = re.compile('[%s]' % ''.join((re.escape(c) for c in JUNK)))

def main():
    d = open(SRC, 'rb').read()
    ents = parse_afs(d)
    lines = []
    for ei, (o, s) in enumerate(ents):
        if ei in SKIP_ENTRIES:
            continue
        for t in entry_lines(d[o:o + s]):
            t = t.strip()
            if t:
                lines.append(t)
    print('lines=%d entries=%d' % (len(lines), len(ents)), file=sys.stderr)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('->', OUT, file=sys.stderr)
if __name__ == '__main__':
    main()
