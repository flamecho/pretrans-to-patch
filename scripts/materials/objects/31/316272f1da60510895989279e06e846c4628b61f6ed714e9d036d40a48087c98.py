raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_cdc197b7c8'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_68076ab8c7'))

def parse_gxt(b):
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    ents = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        ents.append(dict(dOff=dOff, dSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return ents

def render_top(top_i, tex=0):
    d = cd.data(top_i)
    if d[:4] != b'GXT\x00':
        print('top%d not GXT (%s)' % (top_i, d[:4]))
        return
    g = parse_gxt(d)
    e = g[tex]
    w, h = (e['w'], e['h'])
    idx = np.frombuffer(d[e['dOff']:e['dOff'] + w * h], dtype=np.uint8).reshape(h, w)
    bg = int(np.bincount(idx.ravel()).argmax())
    print('=== top%d tex%d %dx%d bg=%d fmt=%08x ===' % (top_i, tex, w, h, bg, e['fmt']))
    cols = 72
    rows = int(cols * w / h / 2.2) + 1
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * w / cols)
            x1 = max(x0 + 1, int((rx + 1) * w / cols))
            y0 = int(ry * h / rows)
            y1 = max(y0 + 1, int((ry + 1) * h / rows))
            blk = idx[y0:y1, x0:x1]
            v = (blk != bg).mean()
            line += '#' if v > 0.15 else '.' if v > 0.03 else ' '
        print(line.rstrip())
for i in [2, 8, 3, 10]:
    render_top(i)
    print()
