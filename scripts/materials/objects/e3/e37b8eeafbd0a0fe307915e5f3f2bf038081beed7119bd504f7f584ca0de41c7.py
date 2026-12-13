"""最终提取 v6: R1+R2+R3 解码 + 00/长字节码分段 + LM 质量过滤。
输出 2 个 dialogue 文件 + table.enc 文本。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, json, math, os
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
OPS = {2, 6, 9, 10, 14}
L = json.load(open('lm3.json'))
UNI = dict(L['uni'])
SUPPORT = set(UNI.keys())
FREQ = UNI

def decode(data):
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

def quality(t):
    if len(t) < 2:
        return False
    jp = sum((1 for ch in t if isjp(ch)))
    if jp / len(t) < 0.6:
        return False
    supp = sum((1 for ch in t if ch in SUPPORT))
    if supp / len(t) < 0.72:
        return False
    return True

def build_lines(data):
    toks = decode(data)
    lines = []
    cur = []
    gap = 0

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t and quality(t):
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

def table_text():
    """table.enc -> 干净 SJIS 串 (一行一条)"""
    d = open('out1/table.enc', 'rb').read()
    n = struct.unpack('<I', d[:4])[0]
    out = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', d[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if not C or sz < 10:
            continue
        seg = d[C:C + sz]
        i = 0
        while i < len(seg) - 1:
            if LEAD(seg[i]) and TRAIL(seg[i + 1]):
                j = i
                ch = []
                while j < len(seg) - 1 and LEAD(seg[j]) and TRAIL(seg[j + 1]):
                    try:
                        ch.append(seg[j:j + 2].decode('cp932'))
                    except Exception:
                        break
                    j += 2
                t = ''.join(ch)
                if len(t) >= 2 and sum((1 for c in t if isjp(c))) / len(t) >= 0.6:
                    out.append(t)
                i = max(j, i + 1)
            else:
                i += 1
    seen = set()
    res = []
    for t in out:
        if t not in seen:
            seen.add(t)
            res.append(t)
    with open(_ptp_config.value('input_153f65dd96'), 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(res) + '\n').encode('utf-8'))
    print('table.enc -> %d 条' % len(res))
if __name__ == '__main__':
    go('out1/event.enc', _ptp_config.value('input_9ec4b177e1'), '裏語 薄桜鬼', 55)
    go('out2/event.enc', _ptp_config.value('input_8fa9c6be77'), '暁の調べ', 25)
    table_text()
