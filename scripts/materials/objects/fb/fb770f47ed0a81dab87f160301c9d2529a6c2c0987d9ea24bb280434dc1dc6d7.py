raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, json, collections
body = open(_ptp_config.value('input_ebeaab4676'), 'rb').read()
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
fontmeta = {}
for i, (code, p, ln) in enumerate(tags):
    if code == 62:
        seg = body[p:p + ln]
        fid = struct.unpack('<H', seg[:2])[0]
        nl = seg[2]
        name = seg[3:3 + nl].decode('latin1')
        flags = seg[3 + nl]
        wide = bool(flags & 16)
        i2 = 4 + nl
        codes = []
        fonts.setdefault(fid, [])
        fontmeta[fid] = (name, flags)
        data = seg[i2:]
        if wide:
            codes = [struct.unpack('<H', data[2 * k:2 * k + 2])[0] for k in range(len(data) // 2)]
        else:
            codes = list(data)
        fonts[fid] = codes
    elif code == 48:
        seg = body[p:p + ln]
        fid = struct.unpack('<H', seg[:2])[0]
        nl = seg[4]
        ng = struct.unpack('<H', seg[5 + nl:7 + nl])[0]
        i2 = 7 + nl + ng * (4 if seg[2] & 16 else 2)
        ct = struct.unpack('<H', seg[i2:i2 + 2])[0]
        ci = ct + 5 + nl + 2
        fonts[fid] = [struct.unpack('<H', seg[ci + 2 * k:ci + 2 * k + 2])[0] for k in range(ng)]
        fontmeta[fid] = (seg[5:5 + nl].decode('latin1'), seg[2])
print('fonts', {k: (fontmeta[k][0], len(fonts[k])) for k in fonts})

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
    adv = 0
    try:
        first = True
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                return (out, adv) if br.bit // 8 == len(seg) and out else None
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
                s += chr(cs[g]) if 32 <= cs[g] < 12288 else '?'
                adv += a
            out.append(s)
    except IndexError:
        return None
    return None
res = []
none = []
amb = 0
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    try:
        br = BR(seg, 16)
        nb = br.get(5)
        br.bit += 4 * nb
    except IndexError:
        none.append((i, ln))
        continue
    start = max(2, (br.bit + 7) // 8 - 1)
    cands = []
    for j in range(start, min(ln - 3, start + 10)):
        r = dec(seg, j)
        if r:
            cands.append((j, r))
    if len(cands) == 1:
        j, r = cands[0]
        res.append((i, p, ln, j, seg[j], seg[j + 1], r[0], r[1], nb))
    elif len(cands) > 1:
        amb += 1
    else:
        none.append((i, ln))
print('unique', len(res), 'amb', amb, 'none', len(none))
print('none lens', collections.Counter((l // 20 * 20 for _, l in none)).most_common(6))
json.dump([[r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]] for r in res], open(_ptp_config.value('input_79fffa1e74'), 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(none, open(_ptp_config.value('input_62ec6247e9'), 'w'))
