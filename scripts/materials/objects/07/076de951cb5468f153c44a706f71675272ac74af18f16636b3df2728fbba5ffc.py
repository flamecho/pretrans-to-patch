raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_5c0ca9429c'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_2bbc59e9d3'))

def nested_blob(pid, sub):
    d = cd.data(pid)
    _, _, cnt, _ = struct.unpack_from('<4sIII', d, 0)
    eo = 16 + 4 * cnt + 15 & ~15
    raw = d[eo:eo + 12 * cnt]
    o, ds, s = struct.unpack_from('<III', raw, 12 * sub)
    blob = d[o:o + s]
    if blob[:1] == b'x':
        try:
            blob = zlib.decompress(blob)
        except Exception:
            pass
    return blob

def parse_gxt(b):
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    ents = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        ents.append(dict(dOff=dOff, dSize=dSize, palIdx=palIdx, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h, mip=mip))
    return dict(p4c=p4c, p8c=p8c, ents=ents)
d = cd.data(45)
_, _, cnt, _ = struct.unpack_from('<4sIII', d, 0)
eo = 16 + 4 * cnt + 15 & ~15
raw = d[eo:eo + 12 * cnt]
small = []
for j in range(cnt):
    o, ds, s = struct.unpack_from('<III', raw, 12 * j)
    blob = d[o:o + s]
    if blob[:1] == b'x':
        try:
            blob = zlib.decompress(blob)
        except:
            pass
    if blob[:4] != b'GXT\x00':
        continue
    g = parse_gxt(blob)
    for k, e in enumerate(g['ents']):
        if e['w'] <= 128 and e['h'] <= 128:
            small.append((j, k, e['w'], e['h'], e['fmt'] >> 24))
print('small GXTs in CDAR45:', len(small))
print('size histogram:', sorted(set(((w, h) for _, _, w, h, _ in small))))
print('first few:', small[:20])

def render(pid, sub, tex):
    b = nested_blob(pid, sub)
    g = parse_gxt(b)
    e = g['ents'][tex]
    w, h = (e['w'], e['h'])
    idx = np.frombuffer(b[e['dOff']:e['dOff'] + w * h], dtype=np.uint8).reshape(h, w)
    bg = int(np.bincount(idx.ravel()).argmax())
    print('--- n%d.%d tex%d %dx%d bg=%d ---' % (pid, sub, tex, w, h, bg))
    for yy in range(h):
        line = ''
        for xx in range(w):
            line += '#' if idx[yy, xx] != bg else ' '
        print(line)
for sub, tex, w, h, fmt in small[:6]:
    render(45, sub, tex)
    print()
