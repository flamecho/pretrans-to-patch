raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_30cc569546'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_d07e3b828c'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_3ff1db0a71'))

def load(eid, swz=True):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[0]
    w, h = (it['w'], it['h'])
    nblocks = w // 4 * (h // 4)
    data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
    img = decode_dxt5(data, w, h)
    if swz:
        img = unswizzle_blocks(img, w, h)
    return (img[:, :, 3], w, h)
eid = 25
a, w, h = load(eid)
pitch = 16
cols = w // pitch
print('page', eid, '%dx%d pitch%d -> %dx%d cells' % (w, h, pitch, cols, h // pitch))
for ry in (0, 1):
    for rx in range(cols):
        cell = a[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
        print('--- r%d c%d ink%.2f ---' % (ry, rx, (cell > 16).mean()))
        for yy in range(0, pitch, max(1, pitch // 10)):
            line = ''.join(('#' if cell[yy, xx] > 16 else ' ' for xx in range(0, pitch, max(1, pitch // 10))))
            print(line)
