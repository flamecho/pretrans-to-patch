raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_f60096f08f'), 'rb').read()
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

    def i16(s):
        v = struct.unpack('<h', s.b[s.i:s.i + 2])[0]
        s.i += 2
        return v

    def u32(s):
        v = struct.unpack('<I', s.b[s.i:s.i + 4])[0]
        s.i += 4
        return v

    def rect(s):
        b0 = s.u8()
        nb = b0 >> 3
        s.i += (5 + 4 * nb + 7) // 8 - 1

    def matrix(s):
        b0 = s.u8()
        s.i += ((b0 >> 4) * 2 + (b0 & 15) + 7) // 8

    def strz(s):
        j = s.b.index(b'\x00', s.i)
        v = s.b[s.i:j]
        s.i = j + 1
        return v
for idx, (code, p, ln) in enumerate(tags):
    if code != 48:
        continue
    r = R(body[p:p + ln])
    cid = r.u16()
    flags = r.u8()
    lang = r.u8()
    namelen = r.u8()
    name = r.b[r.i:r.i + namelen].decode('latin1')
    r.i += namelen
    nglyph = r.u16()
    print('DefineFont2 tag', idx, 'cid', cid, 'flags', hex(flags), 'name', name, 'nglyph', nglyph, 'len', ln)
    wide = flags & 8
    wideoff = flags & 16
    offs = [r.u32() if wideoff else r.u16() for _ in range(nglyph)]
    codetable_offset = r.u16()
    print('   codeTableOffset', codetable_offset, 'at', r.i)
