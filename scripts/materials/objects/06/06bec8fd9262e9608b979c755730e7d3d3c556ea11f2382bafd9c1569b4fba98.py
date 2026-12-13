raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, json
body = open(_ptp_config.value('input_9eece6265f'), 'rb').read()
nbits = body[0] >> 3
pos = (5 + 4 * nbits + 7) // 8 + 4
tags = []
while pos < len(body):
    cl = struct.unpack('<H', body[pos:pos + 2])[0]
    code = cl >> 6
    ln = cl & 63
    pos += 2
    if ln == 63:
        ln = struct.unpack('<I', body[pos:pos + 4])[0]
        pos += 4
    tags.append((code, pos, ln))
    pos += ln
    if code == 0:
        break
fonts = {}
for i, (code, p, ln) in enumerate(tags):
    if code != 48:
        continue
    seg = body[p:p + ln]
    cid = struct.unpack('<H', seg[:2])[0]
    nl = seg[4]
    ng = struct.unpack('<H', seg[5 + nl:7 + nl])[0]
    i2 = 7 + nl + ng * 2
    ct = struct.unpack('<H', seg[i2:i2 + 2])[0]
    ci = ct + 5 + nl + 2
    fonts[cid] = [struct.unpack('<H', seg[ci + 2 * k:ci + 2 * k + 2])[0] for k in range(ng)]

class BR:

    def __init__(s, b, bit=0):
        s.b = b
        s.bit = bit

    def get(s, n):
        if n == 0:
            return 0
        if s.bit + n > len(s.b) * 8:
            raise IndexError
        v = 0
        for _ in range(n):
            v = v << 1 | s.b[s.bit >> 3] >> 7 - (s.bit & 7) & 1
            s.bit += 1
        return v

    def align(s):
        s.bit = s.bit + 7 & ~7

    def byte(s):
        s.align()
        if s.bit + 8 > len(s.b) * 8:
            raise IndexError
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v

    def u16(s):
        s.align()
        if s.bit + 16 > len(s.b) * 8:
            raise IndexError
        v = struct.unpack('<H', s.b[s.bit >> 3:(s.bit >> 3) + 2])[0]
        s.bit += 16
        return v

    def skip(s, n):
        s.align()
        s.bit += 8 * n

def dec(seg, j):
    gb, ab = (seg[j], seg[j + 1])
    if not (1 <= gb <= 16 and 1 <= ab <= 16):
        return None
    br = BR(seg, (j + 2) * 8)
    fid = None
    out = []
    advsum = 0
    try:
        first = True
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                if br.bit // 8 != len(seg):
                    return None
                return (out, advsum) if out else None
            if fl & 112:
                return None
            if first and (not fl & 128):
                return None
            first = False
            if fl & 128:
                fid = br.u16()
            if fl & 4:
                br.skip(3)
            if fl & 1:
                br.skip(2)
            if fl & 2:
                br.skip(2)
            if fl & 8:
                br.skip(2)
            n = br.byte()
            if n == 0:
                return None
            if fid not in fonts:
                return None
            cs = fonts[fid]
            s = ''
            for _ in range(n):
                g = br.get(gb)
                a = br.get(ab)
                if g >= len(cs):
                    return None
                s += chr(cs[g])
                advsum += a
            out.append(s)
    except IndexError:
        return None
    return None

def bounds(seg):
    br = BR(seg, 16)
    try:
        nb = br.get(5)
        xs = [br.get(nb) for _ in range(4)]
        return (nb, xs)
    except IndexError:
        return None
recs = []
amb = 0
none = 0
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    b = bounds(seg)
    if not b:
        none += 1
        continue
    nb, xs = b
    start = max(2, (16 + 5 + 4 * nb + 7) // 8 - 1)
    cands = []
    for j in range(start, min(ln - 3, start + 10)):
        r = dec(seg, j)
        if r:
            cands.append((j, r))
    if len(cands) == 1:
        recs.append((i, p, ln, cands[0][0], seg[cands[0][0]], seg[cands[0][0] + 1], cands[0][1][0], nb, xs))
    elif len(cands) > 1:
        amb += 1
        recs.append((i, p, ln, -1, 0, 0, [c[1][0] for c in cands], nb, xs))
    else:
        none += 1
print('unique', sum((1 for r in recs if r[3] >= 0)), 'ambiguous', amb, 'none', none)
for r in recs[:3]:
    print(r[0], r[2], r[3], r[7])
json.dump([[r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in recs], open(_ptp_config.value('input_1155bc2890'), 'w', encoding='utf-8'), ensure_ascii=False)
