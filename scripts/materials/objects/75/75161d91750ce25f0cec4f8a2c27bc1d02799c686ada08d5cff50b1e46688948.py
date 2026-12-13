raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
import numpy as np
sys.path.insert(0, _ptp_config.value('input_a301f828ef'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_70a90f1c76'))

def get(i):
    raw = cd.raw(i)
    if raw[0] == 120:
        try:
            return zlib.decompress(raw)
        except Exception:
            pass
    return raw
b = get(2620)
print('len', len(b), 'magic', b[:4])

def parse_gxt(b):
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    print('GXT ver=%d texCount=%d dataOff=%d dataSize=%d p4c=%d p8c=%d' % (version, texCount, dataOffset, dataSize, p4c, p8c))
    entries = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        entries.append(dict(dOff=dOff, dSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return entries
ents = parse_gxt(b)
for i, e in enumerate(ents):
    print('  tex%d fmt=%08x type=%08x typHi=%d w=%d h=%d dOff=%d dSize=%d palIdx=%d' % (i, e['fmt'], e['typ'], e['typ'] >> 28, e['w'], e['h'], e['dOff'], e['dSize'], e['palIdx']))
e = ents[0]
w, h = (e['w'], e['h'])
fmt = e['fmt'] & 4278190080
print('fmt hi', hex(fmt))
data = b[e['dOff']:e['dOff'] + e['dSize']]
idx = np.frombuffer(data, dtype=np.uint8).reshape(h, w)
print('index histogram (value:count):')
uniq, counts = np.unique(idx, return_counts=True)
for u, c in zip(uniq, counts):
    print('   %3d : %8d' % (u, c))
p8off = e['dOff'] + e['dSize'] - (b[8 + 12] and 0)
import struct as _s
_, _, _, _, p4c, p8c, _ = _s.unpack_from('<IIIIIII', b, 4)
pal_base = e['dOff'] + e['dSize'] - p8c * 1024
pal = np.frombuffer(b[pal_base + e['palIdx'] * 1024:pal_base + e['palIdx'] * 1024 + 1024], dtype=np.uint8).reshape(256, 4)
print('palette sample (idx: RGBA):')
for j in range(0, 16):
    print('   %3d : %3d %3d %3d %3d' % (j, pal[j, 0], pal[j, 1], pal[j, 2], pal[j, 3]))
print('palette row0 min/max R,G,B,A:', pal[:, 0].min(), pal[:, 0].max(), pal[:, 1].min(), pal[:, 1].max(), pal[:, 2].min(), pal[:, 2].max(), pal[:, 3].min(), pal[:, 3].max())
