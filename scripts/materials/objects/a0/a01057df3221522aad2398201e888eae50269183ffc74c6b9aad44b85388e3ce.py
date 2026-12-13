"""Test: maybe the font atlas is UNCOMPRESSED L8 (1 byte/pixel), not DXT5.
nblocks*16 = 65536 = 256*256, so raw L8 is plausible."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_21fee2fc96'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_34c34d5775'))
SINGLES = []
for i in range(cd.count):
    try:
        raw = cd.raw(i)
        d2 = zlib.decompress(raw) if raw[0] == 120 else raw
    except:
        continue
    if d2[:4] == b'GT1G':
        _, _, tc, _, _ = struct.unpack_from('<IIIII', d2, 8)
        if tc == 1:
            SINGLES.append(i)

def get(eid):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    _, dataOff, _, _, _ = struct.unpack_from('<IIIII', d, 8)
    offs = struct.unpack_from('<I', d, dataOff)[0]
    eo = dataOff + offs
    mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
    p = eo + 8
    if extHdr > 0:
        p += struct.unpack_from('<I', d, p)[0]
    w = 1 << (dim & 15)
    h = 1 << ((dim & 240) >> 4)
    return (d, p, w, h, fmt, swizzle, extHdr)
d, p, w, h, fmt, swizzle, extHdr = get(SINGLES[0])
print('fmt byte=%d (0x%02x)  swizzle=%d  extHdr=%d  w=%d h=%d' % (fmt, fmt, swizzle, extHdr, w, h))
print('pixel data len =', len(d) - p, '  expected L8 =', w * h, '  expected DXT5 =', w // 4 * (h // 4) * 16)
print('first 32 bytes of pixel data:', d[p:p + 32].hex())
img = np.frombuffer(d[p:p + w * h], dtype=np.uint8).reshape(h, w).astype(np.float32)
RAMP = ' .:-=+*#%@'

def show(img1, c, thr=110):
    cy = c % 256 // 16
    cx = c % 256 % 16
    cell = img1[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16]
    lo, hi = (cell.min(), cell.max())
    if hi > lo:
        cell = (cell - lo) / (hi - lo)
    for y in range(16):
        print(''.join((RAMP[min(9, int(cell[y, x] * 9))] if cell[y, x] * 255 > thr else ' ' for x in range(16))))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
print('\n=== L8 raw interpretation ===')
print('Known 14=あ 15=い 20=が 1=ぇ 127=‥')
for c in [14, 15, 20, 1, 127, 30, 50, 91, 93, 97, 98, 99, 100, 101, 102]:
    print('\n--- cell %d (%s) ---' % (c, mp.get(c, '(unk)')))
    show(img, c)
