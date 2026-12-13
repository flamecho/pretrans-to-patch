"""
裏語薄桜鬼 (PSP) 提取器 v9
编码模型 (由 .l 字库表 + 字节流结构实证):
  1) 汉字/标点/片假名/全角英数 : 2 字节 Shift-JIS (cp932)
  2) 平假名 : 可省略高位 0x82, 写作单字节
     单字节合法区 = 0xA0..0xDF 且低位半字节 != 0xC/0xD (0x?C/0x?D 被指令占用)
  3) 其余字节 = 指令流

v9 新增降噪规则 (由精确 hex dump 实证):
  A) 单字节假名必须"挂靠"到相邻的 2 字节 SJIS, 孤立假名串 = 操作数 -> 剔除
  B) 文本串最小长度 2
  C) 全角拉丁字母/罗马数字等"非日文常用"字符集, 出现在日文中间时判为噪声字节 -> 剔除该字符
"""
import struct, sys, os, io, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA_TRAIL = set((b for b in range(160, 224) if b & 15 not in (12, 13)))

def sjis2(a, b):
    """2 字节文本:
       - 0x82 + [0x40..0x91] : 字库的"重绘槽", 实为平假名 0x82(b+0x60)
         (直接按 cp932 解会得到 Ｅ/Ｍ/Ｄ/５/７ 等全角符号 —— 由字库表 + 上下文实证)
       - 其余 : 标准 cp932 双字节
    """
    if a == 130 and 64 <= b <= 145:
        try:
            return bytes([130, b + 96]).decode('cp932')
        except Exception:
            return None
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        ch = bytes([a, b]).decode('cp932')
        return ch if ch else None
    except Exception:
        return None

def kana1(b):
    if b not in KANA_TRAIL:
        return None
    try:
        return bytes([130, b]).decode('cp932')
    except Exception:
        return None

def tokenize(e):
    """贪心切成 token 列表 [(kind, off, raw, ch)] kind: S=2字节SJIS  K=单字节假名  X=指令"""
    n = len(e)
    i = 0
    out = []
    while i < n:
        ch = sjis2(e[i], e[i + 1]) if i + 1 < n else None
        if ch:
            out.append(('S', i, bytes(e[i:i + 2]), ch))
            i += 2
            continue
        k = kana1(e[i])
        if k:
            out.append(('K', i, bytes([e[i]]), k))
            i += 1
            continue
        out.append(('X', i, bytes([e[i]]), None))
        i += 1
    return out

def is_bad_char(c):
    """只过滤"日文对话里几乎不可能出现"的全角拉丁/数字/罗马数字等"""
    o = ord(c)
    if 65313 <= o <= 65338:
        return True
    if 65345 <= o <= 65370:
        return True
    if 65296 <= o <= 65305:
        return True
    if 65339 <= o <= 65344:
        return True
    if 65371 <= o <= 65381:
        return True
    if 8544 <= o <= 8575:
        return True
    if 9312 <= o <= 9471:
        return True
    return False

def build_tokens(toks):
    """合成文本串: [(start, end, text)]  — 应用规则 A/B/C"""
    n = len(toks)
    KeepS = [False] * n
    KeepK = [False] * n
    for i, (kind, off, raw, ch) in enumerate(toks):
        if kind == 'S':
            if is_bad_char(ch):
                continue
            KeepS[i] = True
    for i, (kind, off, raw, ch) in enumerate(toks):
        if kind != 'K':
            continue
        okL = i > 0 and KeepS[i - 1] and (toks[i - 1][1] + len(toks[i - 1][2]) == off)
        okR = i + 1 < n and KeepS[i + 1] and (off + 1 == toks[i + 1][1])
        if okL or okR:
            KeepK[i] = True
        elif i > 0 and toks[i - 1][0] == 'K' and KeepK[i - 1] and (toks[i - 1][1] + 1 == off):
            KeepK[i] = True
    for i in range(n - 2, -1, -1):
        if toks[i][0] == 'K' and (not KeepK[i]):
            if toks[i + 1][0] == 'K' and KeepK[i + 1] and (toks[i][1] + 1 == toks[i + 1][1]):
                KeepK[i] = True
            elif toks[i + 1][0] == 'S' and KeepS[i + 1] and (toks[i][1] + 1 == toks[i + 1][1]):
                KeepK[i] = True
    runs = []
    i = 0
    while i < n:
        kind, off, raw, ch = toks[i]
        take = kind == 'S' and KeepS[i] or (kind == 'K' and KeepK[i])
        if not take:
            i += 1
            continue
        j = i
        s = []
        while j < n:
            k2, o2, r2, c2 = toks[j]
            if k2 in 'SK':
                if not (k2 == 'S' and KeepS[j] or (k2 == 'K' and KeepK[j])):
                    break
                if s and o2 != toks[j - 1][1] + len(toks[j - 1][2]):
                    break
                s.append(c2)
                j += 1
                continue
            break
        txt = ''.join(s)
        if len(txt) >= 2:
            runs.append((toks[i][1], toks[j - 1][1] + len(toks[j - 1][2]), txt))
        i = j if j > i else i + 1
    return runs

def support_set(base):
    ch = set()
    for fn in ('FontData.l', 'FullFontData.l', 'IndDivFontData.l'):
        p = os.path.join(base, fn)
        if not os.path.exists(p):
            continue
        d = open(p, 'rb').read()
        for o in range(8, len(d) - 11, 12):
            v = struct.unpack('<6H', d[o:o + 12])
            if v[0]:
                ch.add(chr(v[0]))
    return ch
TERM = '。．！？!?…―）」』】'
OPENC = set('（「『【')

def build_lines(e, sup, maxbox=26, maxgap=12):
    runs = build_tokens(tokenize(e))
    lines = []
    cur = ''
    prev_end = None
    for st, en, txt in runs:
        gap = st - prev_end if prev_end is not None else 0
        prev_end = en
        if not cur:
            cur = txt
            continue
        new = False
        if gap >= maxgap:
            new = True
        elif len(cur) >= maxbox:
            new = True
        elif cur[-1] in TERM and len(cur) >= 5:
            new = True
        if new:
            lines.append(cur)
            cur = txt
        else:
            cur += txt
    if cur:
        lines.append(cur)
    out = []
    for t in lines:
        t = t.strip()
        if len(t) < 2:
            continue
        jp = sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959))
        if jp < 1:
            continue
        miss = [c for c in t if not (c in sup or c.isascii() or ord(c) in range(12288, 12352))]
        if len(miss) > 0:
            continue
        out.append(t)
    return out

def main(base, outpath):
    sup = support_set(base)
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    lines = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size < 24:
            continue
        e = d[c:c + size]
        lines.extend(build_lines(e, sup))
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('%s -> %d 行 / %d 字' % (outpath, len(lines), sum((len(x) for x in lines))))
    return lines
if __name__ == '__main__':
    L = main(sys.argv[1], sys.argv[2])
    print('--- 抽样 ---')
    for t in L[:20]:
        print('  ', t)
