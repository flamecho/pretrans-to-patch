raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_6cdb47c236'), 'rb').read()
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
        v = s.get(n)
        return v - (1 << n) if v >> n - 1 else v

    def byte(s):
        s.bit = s.bit + 7 & ~7
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v

    def rect(s):
        nb = s.get(5)
        s.get(4 * nb)

    def matrix(s):
        if s.get(1):
            nb = s.get(5)
            s.get(nb * 2)
        if s.get(1):
            nb = s.get(5)
            s.get(nb * 2)
        nb = s.get(5)
        tx = s.sget(nb) if nb else 0
        nb = s.get(5)
        ty = s.sget(nb) if nb else 0
        return (tx, ty)
for idx, (code, p, ln) in enumerate(tags):
    if code != 11:
        continue
    seg = body[p:p + ln]
    br = BR(seg)
    cid = br.get(16)
    br.rect()
    tx, ty = br.matrix()
    gb = br.byte()
    ab = br.byte()
    if idx < 6:
        print('tag', idx, 'len', ln, 'cid', cid, 'gb', gb, 'ab', ab, 'off', br.bit // 8, 'tx', tx, 'ty', ty, seg[br.bit // 8:br.bit // 8 + 12].hex())
