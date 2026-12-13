raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_5cd3c1f805'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_64fb50b105'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_37bd96010b'))

def load(eid, swz):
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

def overview(a, cols=64, thr=16):
    h, w = a.shape
    rows = int(cols * w / h / 2.0) + 1
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * w / cols)
            x1 = max(x0 + 1, int((rx + 1) * w / cols))
            y0 = int(ry * h / rows)
            y1 = max(y0 + 1, int((ry + 1) * h / rows))
            v = a[y0:y1, x0:x1].mean()
            line += '#' if v > thr else ' '
        print(line.rstrip())
for swz in (False, True):
    a, w, h = load(25, swz)
    print('\n===== entry 25 swz=%s =====' % swz)
    overview(a, 64, 16)
