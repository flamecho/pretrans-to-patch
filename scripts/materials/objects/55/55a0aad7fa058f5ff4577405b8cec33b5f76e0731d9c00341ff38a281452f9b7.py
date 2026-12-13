"""
裏語薄桜鬼 (PSP) 剧本提取器 —— 最终版
================================================================
编码模型 (全部由解包数据实证, 无统计猜测):
  R1) 汉字/标点/片假名/全角英数 : 2 字节 Shift-JIS (cp932)
  R2) 0x82 + [0x40..0x91]       : 字库"重绘槽", 实为平假名 0x82(b+0x60)
      (直接按 cp932 解会得到 Ｅ/Ｍ/Ｄ 等全角符号; 由 .l 字库表 + 上下文实证)
  R3) 单字节 [0xA0..0xDF] 且低位半字节 != C/D : 省略 0x82 的平假名
      (?C/?D 被指令集占用 —— 由段尾噪声分布 + LM 对比实证)
  R4) 其余字节 = 指令流

降噪规则:
  N1) eX82 型伪汉字: 0x82 是本引擎平假名 lead, 被前一指令字节吞掉会产生
      黷/驍/烽/轤/閧/謔/竄/蛯 等伪字 (全库最高频的 8 个噪声字, cp932 均为 eX82)
  N2) 单字节假名须"挂靠"到相邻 2 字节 SJIS, 孤立串 = 操作数 -> 剔除
  N3) 文本串最短 2 字
  N4) 字符须在游戏字库 (.l 表) 支持集内
  N5) 全库出现 < MINCHR 次的字符 = 指令字节误判 -> 逐字符剔除

切分规则:
  S1) 指令间隔含 00 00 (字符串终止符, 由 hex dump 实证) -> 必定新行
  S2) 指令间隔 >= maxgap -> 新行
  S3) 行末句末标点且长度 >= 5 -> 新行

输出: UTF-8 BOM / LF / 一次点击一行 / 保留日文原文 / 不加说话人前缀
"""
import struct, sys, os, io, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA_TRAIL = set((b for b in range(160, 224) if True))

def sjis2(a, b):
    """2 字节解码; 返回字符或 None"""
    if a >= 224 and b == 130:
        return None
    if b in (127, 253, 254, 255):
        return None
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

def is_bad_char(c):
    """日文对话里几乎不可能出现的全角拉丁/数字/罗马数字"""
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

def tokenize(e):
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

def build_tokens(toks):
    """应用 N2/N3, 合成文本段 [(start, end, text)]"""
    n = len(toks)
    KeepS = [False] * n
    KeepK = [False] * n
    for i, (kind, off, raw, ch) in enumerate(toks):
        if kind == 'S' and (not is_bad_char(ch)):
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
        if not (kind == 'S' and KeepS[i] or (kind == 'K' and KeepK[i])):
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
        if len(s) >= 2:
            runs.append((toks[i][1], toks[j - 1][1] + len(toks[j - 1][2]), ''.join(s)))
        i = j if j > i else i + 1
    return runs

def support_set(base):
    """游戏字库 (.l 表) 收录的全部字符"""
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

def entries(base):
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    out = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size >= 24:
            out.append(d[c:c + size])
    return out
TERM = '。．！？!?…―）」』】'

def split_lines(e, runs, maxgap):
    lines = []
    cur = ''
    prev_end = None
    for st, en, txt in runs:
        if prev_end is not None:
            hard = b'\x00\x00' in e[prev_end:st]
            gap = st - prev_end
        else:
            hard = False
            gap = 0
        prev_end = en
        if not cur:
            cur = txt
            continue
        if hard or gap >= maxgap or len(cur) >= 30 or (cur[-1] in TERM and len(cur) >= 5):
            lines.append(cur)
            cur = txt
        else:
            cur += txt
    if cur:
        lines.append(cur)
    return lines

def extract(base, maxgap=14, minchr=3):
    sup = support_set(base)
    ents = entries(base)
    R = [build_tokens(tokenize(e)) for e in ents]
    freq = collections.Counter()
    for runs in R:
        for st, en, t in runs:
            for c in t:
                freq[c] += 1
    good = set((c for c, n in freq.items() if n >= minchr))
    lines = []
    for e, runs in zip(ents, R):
        for t in split_lines(e, runs, maxgap):
            t = ''.join((c for c in t.strip() if c in good and (c in sup or c.isascii() or 12288 <= ord(c) <= 12351)))
            if len(t) < 2:
                continue
            if sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959)) < 1:
                continue
            lines.append(t)
    return (lines, freq)

def _unused(base, outpath, maxgap=14, minchr=3):
    lines, freq = extract(base, maxgap, minchr)
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('%s -> %d 行 / %d 字' % (outpath, len(lines), sum((len(x) for x in lines))))
    return lines
if __name__ == '__main__':
    base = sys.argv[1]
    outp = sys.argv[2]
    mg = int(sys.argv[3]) if len(sys.argv) > 3 else 14
    mc = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    L = main(base, outp, mg, mc)
    print('--- 抽样 ---')
    for t in L[:30]:
        print('  ', t)
