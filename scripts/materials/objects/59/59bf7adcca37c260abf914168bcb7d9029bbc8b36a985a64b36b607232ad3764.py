"""
裏語薄桜鬼 (PSP) 最终提取器 v8  —— 编码模型已由字库表 + 字节流结构实证确定
  1) 汉字/标点/片假名/全角英数 : 2 字节 Shift-JIS (cp932)
  2) 平假名                    : 可省略高位 0x82, 写作单字节 (SJIS 低字节)
     单字节合法区 = 0xA0..0xDF 且低位半字节 != 0xC/0xD
     (0x?C / 0x?D 被指令集占用, 是操作码不是假名 —— 由段尾噪声分布实证)
  3) 其余字节 = 指令流
输出规范: UTF-8 BOM / LF / 一次点击一行 / 行内换行合并 / 保留日文原文 / 不加说话人前缀
"""
import struct, sys, os, io
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA = set((b for b in range(160, 224) if b & 15 not in (12, 13)))

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        ch = bytes([a, b]).decode('cp932')
        return ch if ch != '\x00' else None
    except Exception:
        return None

def decode_runs(e):
    """把一条 entry 切成 [{'txt':..,'gap':..}] 文本段序列"""
    n = len(e)
    out = []
    i = 0
    while i < n - 1:
        ch = sjis(e[i], e[i + 1])
        if ch:
            j = i
            s = [ch]
            i += 2
            while i < n - 1:
                c2 = sjis(e[i], e[i + 1])
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            st = j
            en = i
        elif e[i] in KANA:
            try:
                k = bytes([130, e[i]]).decode('cp932')
            except Exception:
                k = None
            if not k:
                i += 1
                continue
            j = i
            s = [k]
            i += 1
            while i < n:
                c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            st = j
            en = i
        else:
            i += 1
            continue
        nxt = e.find(b'\x00', en)
        out.append([st, en, ''.join(s)])
    return out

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
TERM = '。．！？!?…―'

def build_lines(e, sup, maxbox=24, maxgap=16):
    runs = decode_runs(e)
    lines = []
    cur = ''
    prev_end = None
    for k, (st, en, txt) in enumerate(runs):
        gap = st - prev_end if prev_end is not None else 0
        prev_end = en
        new = False
        if not cur:
            cur = txt
            continue
        if gap >= maxgap:
            new = True
        elif len(cur) >= maxbox:
            new = True
        elif cur[-1] in TERM and len(cur) >= 6:
            new = True
        if new:
            if cur:
                lines.append(cur)
            cur = txt
        else:
            cur += txt
    if cur:
        lines.append(cur)
    out = []
    for t in lines:
        t = t.replace('\u3000', '\u3000').strip()
        if len(t) < 2:
            continue
        jp = sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959))
        if jp < 1:
            continue
        ok = sum((1 for c in t if c in sup or c.isascii()))
        if ok / len(t) < 0.7:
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
    base = sys.argv[1]
    outp = sys.argv[2]
    L = main(base, outp)
    print('--- 抽样 ---')
    for t in L[:15]:
        print('  ', t)
