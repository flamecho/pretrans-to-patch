raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, json, collections
body = open(_ptp_config.value('input_9f52ed4146'), 'rb').read()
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

    def sget(s, n):
        if n == 0:
            return 0
        v = s.get(n)
        return v - (1 << n) if v >> n - 1 else v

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

def decode(seg, j):
    gb, ab = (seg[j], seg[j + 1])
    if not (1 <= gb <= 16 and 1 <= ab <= 16):
        return None
    br = BR(seg, (j + 2) * 8)
    fid = None
    recs = []
    texts = []
    try:
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                return (gb, ab, recs, texts) if br.bit // 8 == len(seg) else None
            if fl & 112 or fl & 3 == 3:
                return None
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
            gs = []
            for _ in range(n):
                g = br.get(gb)
                br.get(ab)
                if g >= len(cs):
                    return None
                gs.append(g)
            recs.append((fid, n))
            texts.append(''.join((chr(cs[g]) for g in gs)))
    except IndexError:
        return None
    return None
res = []
fail = 0
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    nb = seg[2] >> 3
    rb = 5 + 4 * nb
    start = (16 + rb + 7) // 8
    cand = None
    for j in range(max(2, start - 1), min(ln - 3, start + 7)):
        r = decode(seg, j)
        if r:
            if cand:
                cand = None
                break
            cand = (j, r)
    if cand:
        res.append((i, p, ln, cand[0], cand[1]))
    else:
        fail += 1
print('decoded', len(res), 'fail/ambig', fail)
longs = [r for r in res if sum((len(t) for t in r[4][3])) > 40]
print('with >40 chars', len(longs))
for r in longs[:6]:
    print(r[0], r[2], 'j', r[3], 'gb', r[4][0], 'ab', r[4][1], [t[:70] for t in r[4][3]])
json.dump([[r[0], r[1], r[2], r[3], r[4][0], r[4][1], r[4][3]] for r in res], open(_ptp_config.value('input_50bcca8cdc'), 'w', encoding='utf-8'), ensure_ascii=False)
