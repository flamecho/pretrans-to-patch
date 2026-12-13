raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_c8eeefe4f6'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_3666644ded'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_f65d63edd2'))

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
a, w, h = load(25)
pitch = 16

def cellascii(ry, rx):
    cell = a[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
    print('--- cell r%d c%d ink%.2f ---' % (ry, rx, (cell > 16).mean()))
    for yy in range(0, pitch, max(1, pitch // 10)):
        line = ''.join(('#' if cell[yy, xx] > 16 else ' ' for xx in range(0, pitch, max(1, pitch // 10))))
        print(line)
print('=== assuming CODE-ORDER: cells for 0x0e..0x13 (should be あいうえおか) ===')
for code in (14, 15, 16, 17, 18, 19):
    rx = code % 16
    ry = code // 16
    cellascii(ry, rx)
