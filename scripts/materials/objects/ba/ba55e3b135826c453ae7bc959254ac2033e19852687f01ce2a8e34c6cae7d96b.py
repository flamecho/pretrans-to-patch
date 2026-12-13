raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_4bb9da9676'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_87cf878c88'))
eid = 25
raw = cd.raw(eid)
d = zlib.decompress(raw) if raw[0] == 120 else raw
fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', d, 8)
offs = struct.unpack_from('<%dI' % texCount, d, dataOffset)
eo = dataOffset + offs[0]
mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
w = 1 << (dim & 15)
h = 1 << ((dim & 240) >> 4)
print('fmt=0x%x dim=0x%x w=%d h=%d swz=%d' % (fmt, dim, w, h, swizzle))
dataPos = eo + 8 + (struct.unpack_from('<I', d, eo + 8)[0] if extHdr > 0 else 0)
a = np.frombuffer(d[dataPos:dataPos + w * h], dtype=np.uint8).reshape(h, w)
print('a min/max', int(a.min()), int(a.max()), 'hist', np.bincount(a).tolist()[:6] if a.max() < 8 else 'many')
sub = a[0:64, 0:64]
print('--- top-left 64x64 (L8, # = value>32) ---')
for yy in range(0, 64, 2):
    line = ''.join(('#' if sub[yy, xx] > 32 else '+' if sub[yy, xx] > 8 else ' ' for xx in range(0, 64, 2)))
    print(line)
