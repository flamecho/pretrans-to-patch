raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_2dcb74f005'), 'rb').read()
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

    def sget(s, n):
        if n == 0:
            return 0
        v = s.get(n)
        return v - (1 << n) if v >> n - 1 else v

    def align(s):
        s.bit = s.bit + 7 & ~7

    def byte(s):
        s.align()
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v

    def rect(s):
        nb = s.get(5)
        return [s.sget(nb) for _ in range(4)]

    def matrix(s):
        sx = sy = r0 = r1 = 0
        if s.get(1):
            nb = s.get(5)
            sx = s.sget(nb)
            sy = s.sget(nb)
        if s.get(1):
            nb = s.get(5)
            r0 = s.sget(nb)
            r1 = s.sget(nb)
        nb = s.get(5)
        tx = s.sget(nb)
        nb = s.get(5)
        ty = s.sget(nb)
        return (tx, ty)
for i, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    if i > 200:
        break
    seg = body[p:p + ln]
    br = BR(seg)
    cid = br.get(16)
    b = br.rect()
    tx, ty = br.matrix()
    gb = br.byte()
    ab = br.byte()
    print(f'tag{i} len{ln} cid{cid} bounds{b} t({tx},{ty}) gb{gb} ab{ab} off{br.bit // 8}')
    if i > 160:
        break
