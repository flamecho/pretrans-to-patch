raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_e1f7d8bc82'))
from g1t_final import parse_g1t
sys.path.insert(0, _ptp_config.value('input_f49c2acba2'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_26ed860355'))
eid = 25
raw = cd.raw(eid)
d = zlib.decompress(raw) if raw[0] == 120 else raw
info = parse_g1t(d)
it = info[0]
w, h = (it['w'], it['h'])
dataPos = it['dataPos']
total = len(d) - dataPos
print('w,h', w, h, 'dataPos', dataPos, 'avail bytes', total)
print('bytes for bpp: L8=%d DXT1=%d DXT5=%d RGBA8=%d' % (w * h, w * h // 2, w * h, w * h * 4))

def overview(a, cols=64, thr=32, invert=False):
    hh, ww = a.shape
    rows = int(cols * ww / hh / 2.0) + 1
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * ww / cols)
            x1 = max(x0 + 1, int((rx + 1) * ww / cols))
            y0 = int(ry * hh / rows)
            y1 = max(y0 + 1, int((ry + 1) * hh / rows))
            v = a[y0:y1, x0:x1].mean()
            ink = v < thr if invert else v > thr
            line += '#' if ink else ' '
        print(line.rstrip())
if total >= w * h:
    a8 = np.frombuffer(d[dataPos:dataPos + w * h], dtype=np.uint8).reshape(h, w)
    print('\n--- L8 (a8) overview thr>32 ---')
    overview(a8, 64, 32, False)
    print('--- L8 overview thr<32 (inverted) ---')
    overview(a8, 64, 32, True)
if total >= w * h * 4:
    a32 = np.frombuffer(d[dataPos:dataPos + w * h * 4], dtype=np.uint8).reshape(h, w, 4)
    print('\n--- RGBA8 R-channel thr>128 ---')
    overview(a32[:, :, 0].astype(np.float32), 64, 128, False)
