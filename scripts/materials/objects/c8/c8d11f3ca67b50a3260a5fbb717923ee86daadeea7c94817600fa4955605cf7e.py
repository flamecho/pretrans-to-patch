"""Font atlas (CDAR entry 2706) reader: GXT v0x10000003, 116 x I4 448x112, 28x28 cells."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
sys.path.insert(0, _ptp_config.value('input_78f520604b'))
from cdarx import CDAR
DATA = _ptp_config.value('input_341305c1c8')
GEN = 2706
_c = CDAR(DATA)
D = _c.data(GEN)
print('entry len', len(D))
print('magic', D[:4])
ver, texCount, dataOffset, dataSize, p4, p8, zero = struct.unpack_from('<7I', D, 4)
print('ver=%08x texCount=%d dataOffset=%d dataSize=%d p4=%d p8=%d zero=%d' % (ver, texCount, dataOffset, dataSize, p4, p8, zero))
p8off = dataOffset + dataSize - p8 * 1024
p4off = p8off - p4 * 64
print('p4off', p4off, 'p8off', p8off)
PAL = np.frombuffer(D[p4off:p4off + 64], np.uint8).reshape(16, 4)
print('palette:')
print(PAL)
CELL = 28
COLS, ROWS = (16, 4)
PER_PAGE = COLS * ROWS

def page_alpha(t):
    eo = 32 + t * 32
    do, ds, pi, fl, ty, fm = struct.unpack_from('<iiiiii', D, eo)
    w, h = struct.unpack_from('<hh', D, eo + 24)
    idx = np.frombuffer(D[do:do + ds], np.uint8)
    px = np.empty(len(idx) * 2, np.uint8)
    px[0::2] = idx >> 4
    px[1::2] = idx & 15
    return PAL[px.reshape(h, w)][:, :, 3]

def glyph_img(gi):
    """gi = global glyph index. return 28x28 alpha."""
    t = gi // PER_PAGE
    r = gi % PER_PAGE // COLS
    c = gi % PER_PAGE % COLS
    a = page_alpha(t)
    return a[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL]
if __name__ == '__main__':
    for t in range(3):
        eo = 32 + t * 32
        do, ds, pi, fl, ty, fm = struct.unpack_from('<iiiiii', D, eo)
        w, h = struct.unpack_from('<hh', D, eo + 24)
        print('t=%d do=%d ds=%d pi=%d fl=%08x ty=%08x fm=%08x w=%d h=%d' % (t, do, ds, pi, fl, ty, fm, w, h))
