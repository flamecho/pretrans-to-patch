raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_9aa3034284'), 'rb').read()
nbits = body[0] >> 3
pos = (5 + 4 * nbits + 7) // 8 + 4
end = len(body)
tags = []
while pos < end:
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

class R:

    def __init__(s, b):
        s.b = b
        s.i = 0

    def u8(s):
        v = s.b[s.i]
        s.i += 1
        return v

    def u16(s):
        v = struct.unpack('<H', s.b[s.i:s.i + 2])[0]
        s.i += 2
        return v

    def rect(s):
        b0 = s.u8()
        nb = b0 >> 3
        s.i += (5 + 4 * nb + 7) // 8 - 1

    def matrix(s):
        b0 = s.u8()
        s.i += ((b0 >> 4) * 2 + (b0 & 15) + 7) // 8

class BR:

    def __init__(s, b, bit=0):
        s.b = b
        s.bit = bit

    def get(s, n):
        v = 0
        for _ in range(n):
            v = v << 1 | s.b[s.bit >> 3] >> 7 - (s.bit & 7) & 1
            s.bit += 1
        return v

    def byte(s):
        s.bit = s.bit + 7 & ~7
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v
fonts = {}
for idx, (code, p, ln) in enumerate(tags):
    if code != 48:
        continue
    r = R(body[p:p + ln])
    cid = r.u16()
    flags = r.u8()
    r.u8()
    nl = r.u8()
    name = r.b[5:5 + nl].decode('latin1')
    ng = struct.unpack('<H', body[p + 5 + nl:p + 7 + nl])[0]
    i = 7 + nl
    wideoff = flags & 16
    i += ng * (4 if wideoff else 2)
    ct = struct.unpack('<H', body[p + i:p + i + 2])[0]
    ci = ct + (5 + nl + 2)
    codes = [struct.unpack('<H', body[p + ci + 2 * k:p + ci + 2 * k + 2])[0] for k in range(ng)]
    fonts[cid] = (name, codes)
    print('font', cid, name, ng, 'ct', ct, 'ci', ci, '->', ''.join((chr(c) if 32 <= c < 127 else '.' for c in codes)))
out = open(_ptp_config.value('input_e0de808697'), 'w', encoding='utf-8')
n_ok = 0
bad = 0
for idx, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    r = R(seg)
    cid = r.u16()
    r.rect()
    r.matrix()
    gb = r.u8()
    ab = r.u8()
    br = BR(seg, r.i * 8)
    fontid = None
    glyphs = []
    ok = True
    while br.bit // 8 < ln:
        fl = br.byte()
        if fl == 0:
            break
        if fl & 128:
            fontid = br.get(16)
        if fl & 64:
            br.get(24)
        if fl & 16:
            br.get(16)
        if fl & 32:
            br.get(16)
        if fl & 128:
            br.get(16)
        n = br.get(8)
        for _ in range(n):
            if br.bit // 8 >= ln:
                ok = False
                break
            glyphs.append(br.get(gb))
            br.get(ab)
    if not ok:
        bad += 1
    codes = fonts.get(fontid, ('?', []))[1]
    s = ''.join((chr(codes[g]) if g < len(codes) and 32 <= codes[g] < 127 else f'<{g}>' for g in glyphs))
    if s:
        out.write(f'{idx}\tfont={fontid}\tn={len(glyphs)}\t{s}\n')
        n_ok += 1
out.close()
print('ok', n_ok, 'bad', bad)
