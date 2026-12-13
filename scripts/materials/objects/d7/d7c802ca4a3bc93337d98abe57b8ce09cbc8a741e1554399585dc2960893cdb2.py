raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_402b6c2af7'), 'rb').read()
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

    def __init__(s, b, i=0):
        s.b = b
        s.i = i

    def u8(s):
        v = s.b[s.i]
        s.i += 1
        return v

    def u16(s):
        v = struct.unpack('<H', s.b[s.i:s.i + 2])[0]
        s.i += 2
        return v

    def u32(s):
        v = struct.unpack('<I', s.b[s.i:s.i + 4])[0]
        s.i += 4
        return v

    def rect(s):
        b0 = s.u8()
        nb = b0 >> 3
        total = (5 + 4 * nb + 7) // 8
        s.i += total - 1

    def matrix(s):
        b0 = s.u8()
        nb = b0 >> 4
        nb2 = b0 & 15
        s.i += (nb * 2 + nb2 + 7) // 8

    def strz(s):
        j = s.b.index(b'\x00', s.i)
        v = s.b[s.i:j]
        s.i = j + 1
        return v
print('--- DefineEditText (37) ---')
for idx, (code, p, ln) in enumerate(tags):
    if code != 37:
        continue
    r = R(body[p:p + ln])
    cid = r.u16()
    r.rect()
    flags = r.u16()
    if flags & 1:
        r.u16()
        r.u16()
    if flags & 2:
        r.i += 3
    if flags & 4:
        r.u8()
    if flags & 8:
        r.u16()
    if flags & 16:
        r.u16()
    if flags & 32 and flags & 1:
        r.u8()
    if flags & 64:
        r.strz()
    print(idx, 'cid', cid, 'flags', hex(flags), 'font', bool(flags & 1))
    if flags & 128:
        t = r.strz()
        print('   TEXT:', t[:400])
