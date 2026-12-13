raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_c90febf3a9'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_cd393bac4d'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_1799946567'))

def load_page(eid, swz=True):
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
    return (img, w, h)
img, w, h = load_page(25)
print('shape', img.shape)
a = img[:, :, 3]
r = img[:, :, 0]
g = img[:, :, 1]
b = img[:, :, 2]
for name, ch in [('A', a), ('R', r), ('G', g), ('B', b)]:
    vals, counts = np.unique(ch, return_counts=True)
    top = list(zip(vals[:6].tolist(), counts[:6].tolist()))
    print('%s hist top:' % name, top, 'min', int(ch.min()), 'max', int(ch.max()))

def overview(ch, thr, invert=False, cols=64):
    rows = int(cols * w / h / 2.0) + 1
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * w / cols)
            x1 = max(x0 + 1, int((rx + 1) * w / cols))
            y0 = int(ry * h / rows)
            y1 = max(y0 + 1, int((ry + 1) * h / rows))
            v = ch[y0:y1, x0:x1].mean()
            ink = v < thr if invert else v > thr
            line += '#' if ink else ' '
        print(line.rstrip())
print('\n--- alpha >32 ---')
overview(a, 32, False, 64)
print('\n--- alpha <32 (inverted) ---')
overview(a, 32, True, 64)
print('\n--- luminance (R) >128 ---')
lum = (r + g + b) / 3.0
overview(lum, 128, False, 64)
