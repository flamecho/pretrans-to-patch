raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, numpy as np
sys.path.insert(0, _ptp_config.value('input_f7e86d222a'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_230d82bd87'))
d = cd.data(2620)
version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', d, 4)
print('ver', version, 'tex', texCount, 'dataOff', dataOffset, 'dataSize', dataSize, 'p4c', p4c, 'p8c', p8c)
eo = 32
dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', d, eo)
print('tex0 dOff', dOff, 'dSize', dSize, 'palIdx', palIdx, 'typ', hex(typ & 4294967295), 'fmt', hex(fmt & 4294967295), 'w', w, 'h', h, 'mip', mip)
pal_start = dOff + dSize - p8c * 1024
pal = d[pal_start:pal_start + p8c * 1024]
print('pal_start', pal_start, 'pal bytes', len(pal))
if p8c:
    palarr = np.frombuffer(pal[:p8c * 1024], dtype=np.uint8).reshape(p8c, 256, 4)
    print('palette0 (256 RGBA):')
    for i in range(8):
        print('  ', i, palarr[0, i].tolist())
idx = np.frombuffer(d[dataOffset:dataOffset + w * h], dtype=np.uint8).reshape(h, w)
print('idx min/max', int(idx.min()), int(idx.max()), 'hist', np.bincount(idx.ravel(), minlength=8).tolist())

def show(px):
    cols = w // px
    rows = h // px
    print('pitch', px, '-> cols', cols, 'rows', rows, 'cells', cols * rows)
    occ = np.zeros((rows, cols))
    for ry in range(rows):
        for rx in range(cols):
            cell = idx[ry * px:(ry + 1) * px, rx * px:(rx + 1) * px]
            occ[ry, rx] = (cell > 0).mean()
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            v = occ[ry, rx]
            line += '#' if v > 0.15 else '.' if v > 0.02 else ' '
        print('%2d|%s' % (ry, line))
for px in (16, 24, 28, 32):
    show(px)
