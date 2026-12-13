raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_d1d57d6429'))
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
sys.path.insert(0, _ptp_config.value('input_8307932453'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_97d15679f9'))

def load_page(eid):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[0]
    w, h = (it['w'], it['h'])
    nblocks = w // 4 * (h // 4)
    data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
    img = decode_dxt5(data, w, h)
    img = unswizzle_blocks(img, w, h)
    return (img, w, h)

def show_page(eid, pitch=16, rows=2, ncols=16):
    img, w, h = load_page(eid)
    a = img[:, :, 3].astype(np.float32)
    print('=== page entry %d  %dx%d  pitch%d ===' % (eid, w, h, pitch))
    cols = w // pitch
    nrows = h // pitch
    occ = np.zeros((nrows, cols))
    for ry in range(nrows):
        for rx in range(cols):
            cell = a[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
            occ[ry, rx] = (cell > 32).mean()
    print('occupancy:')
    for ry in range(nrows):
        line = ''.join(('#' if occ[ry, rx] > 0.02 else '.' if occ[ry, rx] > 0.005 else ' ' for rx in range(cols)))
        print('%2d|%s' % (ry, line))
    for ry in range(min(rows, nrows)):
        for rx in range(min(ncols, cols)):
            cell = a[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
            print('--- cell r%d c%d (ink %.2f) ---' % (ry, rx, occ[ry, rx]))
            for yy in range(0, pitch, max(1, pitch // 14)):
                line = ''.join(('#' if cell[yy, xx] > 32 else ' ' for xx in range(0, pitch, max(1, pitch // 14))))
                print(line)
show_page(25, 16, 2, 16)
