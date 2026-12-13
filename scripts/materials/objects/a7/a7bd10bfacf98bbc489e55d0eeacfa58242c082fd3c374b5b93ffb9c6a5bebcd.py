raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_29caeb9b22'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_960debb89d'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_0b35a6e76a'))
pages = [25, 39, 94, 252, 339, 341, 370, 414, 440, 503, 558, 578, 684, 724, 745, 791, 862, 1027, 1129, 1161, 1239, 1296, 1355, 1356, 1509, 1574, 1816, 1864, 1998, 2109, 2180, 2297, 2341, 2492, 2572, 2585, 2734, 2802, 2830]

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
rows = []
for eid in pages:
    a, w, h = load(eid)
    bg = int(np.bincount(a.ravel()).argmax())
    pitch = 16
    cols = w // pitch
    nrows = h // pitch
    cnt = 0
    total = cols * nrows
    for ry in range(nrows):
        for rx in range(cols):
            cell = a[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
            if (cell > 16).mean() > 0.02:
                cnt += 1
    rows.append((eid, cnt, total, bg))
rows.sort(key=lambda x: -x[1])
print('page : inked_16px_cells / total')
for eid, cnt, total, bg in rows:
    print('  %4d : %3d / %3d   bg=%d' % (eid, cnt, total, bg))
