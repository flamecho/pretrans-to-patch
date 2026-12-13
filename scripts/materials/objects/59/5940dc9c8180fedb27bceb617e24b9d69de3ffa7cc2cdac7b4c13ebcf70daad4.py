raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_3a4d275594'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_77f93dc8cf'))

def get_top(i):
    raw = cd.raw(i)
    if raw[0] == 120:
        try:
            return zlib.decompress(raw)
        except Exception:
            pass
    return raw

def parse_gxt(b):
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    ents = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        ents.append(dict(dOff=dOff, dSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return dict(p4c=p4c, p8c=p8c, dataOffset=dataOffset, dataSize=dataSize, ents=ents)

def coverage(b, g, ei):
    e = g['ents'][ei]
    w, h = (e['w'], e['h'])
    fmt = e['fmt'] & 4278190080
    data = b[e['dOff']:e['dOff'] + e['dSize']]
    if fmt == 2499805184:
        idx = np.frombuffer(data, dtype=np.uint8).reshape(h, w)
        return (idx.astype(np.float32) / 7.0, 'I8')
    if fmt == 2483027968:
        arr = np.frombuffer(data, dtype=np.uint8)
        hi = arr >> 4
        lo = arr & 15
        inter = np.empty(arr.size * 2, dtype=np.uint8)
        inter[0::2] = hi
        inter[1::2] = lo
        idx = inter.reshape(h, w)
        return (idx.astype(np.float32) / 15.0, 'I4')
    return (None, None)
import numpy as np

def ascii_art(cov, cols=96):
    h, w = cov.shape
    rows = max(1, min(54, int(cols * w / h / 2.0) + 1))
    out = []
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * w / cols)
            x1 = max(x0 + 1, int((rx + 1) * w / cols))
            y0 = int(ry * h / rows)
            y1 = max(y0 + 1, int((ry + 1) * h / rows))
            block = cov[y0:y1, x0:x1]
            v = block.mean() if block.size else 0
            line += '#' if v > 0.5 else '.' if v > 0.12 else ' '
        out.append(line.rstrip())
    return '\n'.join(out)

def render(top_i=None, pid=None, sub=None, tex=0, cols=120):
    if top_i is not None:
        b = get_top(top_i)
        name = 'top%d' % top_i
    else:
        raw = cd.data(pid)

        class M:

            def __init__(s, b):
                _, _, cnt, _ = struct.unpack_from('<4sIII', b, 0)
                eo = 16 + 4 * cnt + 15 & ~15
                raw = b[eo:eo + 12 * cnt]
                s.entries = [struct.unpack_from('<III', raw, 12 * j) for j in range(cnt)]

            def data(s, j):
                o, ds, ss = s.entries[j]
                blob = s.b[o:o + ss]
                if len(blob) >= 2 and blob[0] == 120:
                    try:
                        return zlib.decompress(blob)
                    except Exception:
                        return blob
                return blob
        m = M(raw)
        b = m.data(sub)
        name = 'n%d.%d' % (pid, sub)
    g = parse_gxt(b)
    e = g['ents'][tex]
    cov, kind = coverage(b, g, tex)
    if cov is None:
        print('%s tex%d fmt=%08x not I4/I8, skip' % (name, tex, e['fmt']))
        return
    print('=== %s tex%d  %dx%d fmt=%08x type=%08x (%s) ===' % (name, tex, e['w'], e['h'], e['fmt'], e['typ'], kind))
    print(ascii_art(cov, cols))
import sys
targets = [('n', 45, 59), ('n', 45, 10), ('n', 45, 62), ('n', 45, 17), ('n', 45, 4), ('n', 361, 0), ('n', 391, 2), ('n', 2392, 2), ('n', 1756, 2), ('n', 45, 64)]
for t in targets:
    render(pid=t[1], sub=t[2], cols=96)
