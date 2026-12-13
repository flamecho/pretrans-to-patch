raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_ed34901c58'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_d32fa0e1f7'))

def parse_g1t(b):
    fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', b, 8)
    offs = struct.unpack_from('<%dI' % texCount, b, dataOffset)
    out = []
    for t in range(texCount):
        eo = dataOffset + offs[t]
        mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = b[eo:eo + 8]
        p = eo + 8
        ext = b''
        if extHdr > 0:
            extSize = struct.unpack_from('<I', b, p)[0]
            ext = b[p + 4:p + extSize]
            p += extSize
        w = 1 << (dim & 15)
        h = 1 << ((dim & 240) >> 4)
        out.append((t, fmt, w, h, mipUnk >> 4, swizzle, extHdr, ext, p))
    return out
raw = cd.raw(481)
d = zlib.decompress(raw) if raw[0] == 120 else raw
info = parse_g1t(d)
print('total textures', len(info))
for t, fmt, w, h, mip, sw, eh, ext, dp in info[:20]:
    print('tex%3d fmt=0x%02x %dx%d mip=%d sw=0x%02x extHdr=%d ext=%s ints=%s' % (t, fmt, w, h, mip, sw, eh, ext.hex(), struct.unpack('<%dI' % (len(ext) // 4), ext) if len(ext) >= 4 else ()))
for t in [20, 40, 60, 80, 100, 120]:
    fmt, w, h, mip, sw, eh, ext, dp = info[t][1:9] if False else (info[t][1], info[t][2], info[t][3], info[t][4], info[t][5], info[t][6], info[t][7], info[t][8])
    print('tex%3d fmt=0x%02x %dx%d ext=%s ints=%s' % (t, fmt, w, h, ext.hex(), struct.unpack('<%dI' % (len(ext) // 4), ext) if len(ext) >= 4 else ()))
