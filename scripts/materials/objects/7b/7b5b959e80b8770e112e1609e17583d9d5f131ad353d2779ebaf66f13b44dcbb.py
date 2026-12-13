raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, json, collections
body = open(_ptp_config.value('input_6c944095e0'), 'rb').read()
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
    if code == 62:
        seg = body[p:p + ln]
        fid = struct.unpack('<H', seg[:2])[0]
        nl = seg[2]
        flags = seg[3 + nl]
        data = seg[4 + nl:]
        fonts[fid] = [struct.unpack('<H', data[2 * k:2 * k + 2])[0] for k in range(len(data) // 2)] if flags & 16 else list(data)
    elif code == 48:
        seg = body[p:p + ln]
        fid = struct.unpack('<H', seg[:2])[0]
        nl = seg[4]
        ng = struct.unpack('<H', seg[5 + nl:7 + nl])[0]
        i2 = 7 + nl + ng * (4 if seg[2] & 16 else 2)
        ct = struct.unpack('<H', seg[i2:i2 + 2])[0]
        ci = ct + 5 + nl + 2
        fonts[fid] = [struct.unpack('<H', seg[ci + 2 * k:ci + 2 * k + 2])[0] for k in range(ng)]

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

def decode(seg, j):
    gb, ab = (seg[j], seg[j + 1])
    if not (1 <= gb <= 16 and 1 <= ab <= 16):
        return None
    br = BR(seg, (j + 2) * 8)
    fid = None
    runs = []
    adv = 0
    try:
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                return (runs, adv) if runs and all((b == 0 for b in seg[br.bit // 8:])) else None
            if fl & 112:
                return None
            if fl & 128:
                v = br.u16()
                if v:
                    fid = v
            if fl & 8:
                br.skip(2)
            if fl & 4:
                br.skip(3)
            if fl & 2:
                br.skip(2)
            if fl & 1:
                br.skip(0)
            n = br.byte()
            if n == 0:
                return None
            cs = fonts.get(fid)
            if not cs:
                return None
            s = ''
            for _ in range(n):
                g = br.get(gb)
                a = br.get(ab)
                if g >= len(cs):
                    return None
                s += chr(cs[g])
                adv += a
            runs.append(s)
    except IndexError:
        return None
    return None
res = []
bad = []
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    best = None
    nfound = 0
    for j in range(10, 20):
        if j + 2 >= ln:
            break
        r = decode(seg, j)
        if r:
            nfound += 1
            if best is None or sum((len(x) for x in r[0])) > sum((len(x) for x in best[1][0])):
                best = (j, r)
    if best and nfound == 1:
        res.append([i, p, ln, best[0], seg[best[0]], seg[best[0] + 1], best[1][0], best[1][1]])
    elif best:
        res.append([i, p, ln, best[0], seg[best[0]], seg[best[0] + 1], best[1][0], best[1][1], nfound])
    else:
        bad.append((i, ln))
print('decoded', len(res), 'failed', len(bad))
print('multi-candidate', sum((1 for r in res if len(r) > 8)))
json.dump(res, open(_ptp_config.value('input_e19b5dc58a'), 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(bad, open(_ptp_config.value('input_3730dfa1b2'), 'w'))
