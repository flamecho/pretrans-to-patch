"""最终提取 v5:
 解码: R1 SJIS + R2(82 40..91) + R3([op][B], op∈{02,06,09,0a,0e}, B∈A1..DF -> 0x82B)
 分段: 00 段界 或 文本间字节码 >=8B  => 一次点击一行
 输出: UTF-8 BOM + LF
"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
OPS = {2, 6, 9, 10, 14}

def decode(data):
    """-> [(kind, ch, pos)] kind 1=char, 0=code, 2=sep(00)"""
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if c == 0:
            out.append((2, None, i))
            i += 1
            continue
        if i + 1 < n and LEAD(c):
            t = data[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append((1, data[i:i + 2].decode('cp932'), i))
                    i += 2
                    continue
                except Exception:
                    pass
        if c in OPS and i + 1 < n and (161 <= data[i + 1] <= 223):
            try:
                out.append((1, bytes([130, data[i + 1]]).decode('cp932'), i))
                i += 2
                continue
            except Exception:
                pass
        out.append((0, c, i))
        i += 1
    return out

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o in (8230, 12288, 8213, 8216, 8217, 8220, 8221, 12316))

def build_lines(data):
    toks = decode(data)
    lines = []
    cur = []
    gap = 0

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t:
                jp = sum((1 for ch in t if isjp(ch)))
                if len(t) >= 2 and jp / max(1, len(t)) >= 0.5:
                    lines.append(t)
        del cur[:]
    for k, ch, pos in toks:
        if k == 2:
            flush()
            gap = 0
            continue
        if k == 0:
            if cur:
                gap += 1
            continue
        if cur and gap >= 8:
            flush()
        gap = 0
        cur.append(ch)
    flush()
    return lines

def load(path):
    blob = open(path, 'rb').read()
    n = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if C and 40 <= sz <= len(blob):
            ents.append((k, C, sz))
    return (blob, ents)

def go(src, outp, label, show=0):
    blob, ents = load(src)
    lines = []
    for k, C, sz in ents:
        lines += build_lines(blob[C:C + sz])
    with open(outp, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('%-24s -> %6d 行 / %7d 字' % (label, len(lines), sum(map(len, lines))))
    for x in lines[:show]:
        print('   ', x)
    return lines
if __name__ == '__main__':
    go('out1/event.enc', _ptp_config.value('input_9b06c78e5c'), '裏語 薄桜鬼', 70)
