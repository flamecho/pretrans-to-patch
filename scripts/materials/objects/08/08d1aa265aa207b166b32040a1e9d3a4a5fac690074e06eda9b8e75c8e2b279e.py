raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
body = open(_ptp_config.value('input_5130969bd7'), 'rb').read()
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
        if n == 0:
            return 0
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

    def rect(s):
        n = s.get(5)
        return [s.sget(n) for _ in range(4)]

    def matrix(s):
        if s.get(1):
            n = s.get(5)
            s.get(n)
            s.get(n)
        if s.get(1):
            n = s.get(5)
            s.get(n)
            s.get(n)
        n = s.get(5)
        tx = s.sget(n)
        ty = s.sget(n)
        return (tx, ty)

    def align(s):
        s.bit = s.bit + 7 & ~7

    def byte(s):
        s.align()
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v

def parse(seg):
    try:
        br = BR(seg, 16)
        b = br.rect()
        tx, ty = br.matrix()
        gb = br.byte()
        ab = br.byte()
        if not (1 <= gb <= 32 and 1 <= ab <= 32):
            return ('badbits', gb, ab)
        recs = []
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                return ('ok', gb, ab, len(recs), br.bit // 8, tx, ty, b)
            if fl & 112:
                return ('badflag', fl)
            if fl & 8:
                br.get(16)
            if fl & 4:
                br.get(24)
            if fl & 1:
                br.get(16)
            if fl & 2:
                br.get(16)
            if fl & 8:
                br.get(16)
            n = br.get(8)
            recs.append(n)
            for _ in range(n):
                br.get(gb)
                br.get(ab)
        return ('overrun',)
    except IndexError:
        return ('index',)
st = collections.Counter()
good = []
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    r = parse(body[p:p + ln])
    st[r[0]] += 1
    if r[0] == 'ok' and len(good) < 5:
        good.append((i, ln, r))
print(st)
for g in good:
    print(g)
