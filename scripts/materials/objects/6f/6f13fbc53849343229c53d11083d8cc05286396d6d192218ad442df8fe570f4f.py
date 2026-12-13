raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
body = open(_ptp_config.value('input_abea998302'), 'rb').read()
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

def parse(seg, gboff):
    br = BR(seg, gboff * 8)
    gb = br.byte()
    ab = br.byte()
    if not (1 <= gb <= 24 and 1 <= ab <= 24):
        return None
    recs = []
    while True:
        if br.bit // 8 >= len(seg):
            return None
        fl = br.byte()
        if fl == 0:
            return (gb, ab, recs, br.bit // 8)
        if fl & 112:
            return None
        font = None
        col = None
        x = y = hh = None
        if fl & 128:
            font = br.get(16)
            hh = br.get(16)
        if fl & 8:
            col = br.get(24)
        if fl & 4:
            x = br.get(16)
        if fl & 2:
            y = br.get(16)
        n = br.get(8)
        if n == 0:
            return None
        gl = []
        for _ in range(n):
            gl.append((br.get(gb), br.get(ab)))
        recs.append((font, col, x, y, hh, gl))
ok = 0
bad = 0
how = collections.Counter()
examples = []
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    nb = seg[2] >> 3
    rectbits = 5 + 4 * nb
    start = 2 + (rectbits + 7) // 8
    found = None
    for off in range(start, min(start + 8, ln)):
        r = parse(seg, off)
        if r and r[3] == ln - 0 or (r and r[3] >= ln - 1):
            found = (off, r)
            break
    if found:
        ok += 1
        how[found[0] - start] += 1
        if len(examples) < 5:
            examples.append((i, found[0] - start, found[1][0], found[1][1], [(x[0], x[5][:6]) for x in found[1][2][:2]]))
    else:
        bad += 1
print('ok', ok, 'bad', bad, 'delta-hist', how)
for e in examples:
    print(e)
