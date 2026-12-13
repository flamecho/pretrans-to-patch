raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_a823913e14'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_17eea424c0'))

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
    return dict(p4c=p4c, p8c=p8c, dataOffset=dataOffset, texCount=texCount, ents=ents)

def idx_of(b, e):
    w, h = (e['w'], e['h'])
    data = b[e['dOff']:e['dOff'] + w * h]
    if len(data) < w * h:
        return None
    return np.frombuffer(data, dtype=np.uint8).reshape(h, w)

def show_textures(pid, sub):
    b = nested_blob(pid, sub)
    if b[:4] != b'GXT\x00' and b[4:8] != b'GXT\x00':
        print('not GXT at', pid, sub, b[:8])
        return
    g = parse_gxt(b)
    print('GXT n%d.%d texCount=%d p4c=%d p8c=%d' % (pid, sub, g['texCount'], g['p4c'], g['p8c']))
    for i, e in enumerate(g['ents']):
        print('  tex%d w=%d h=%d fmt=%08x typ=%08x dOff=%d dSize=%d' % (i, e['w'], e['h'], e['fmt'], e['typ'], e['dOff'], e['dSize']))

def render_row(pid, sub, tex, pitch, row=0, ncols=20):
    b = nested_blob(pid, sub)
    g = parse_gxt(b)
    e = g['ents'][tex]
    idx = idx_of(b, e)
    if idx is None:
        print('decode fail')
        return
    w, h = (e['w'], e['h'])
    cols = w // pitch
    rows = h // pitch
    bg = int(np.bincount(idx.ravel()).argmax())
    print('=== n%d.%d tex%d %dx%d pitch%d  bg=%d  cols=%d rows=%d ===' % (pid, sub, tex, w, h, pitch, bg, cols, rows))
    occ = np.zeros((rows, cols))
    for ry in range(rows):
        for rx in range(cols):
            cell = idx[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
            occ[ry, rx] = (cell != bg).mean()
    print('occupancy:')
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            v = occ[ry, rx]
            line += '#' if v > 0.02 else '.' if v > 0.005 else ' '
        print('%2d|%s' % (ry, line))
    for c in range(min(ncols, cols)):
        x0 = c * pitch
        x1 = x0 + pitch
        y0 = row * pitch
        y1 = y0 + pitch
        cell = idx[y0:y1, x0:x1]
        print('--- cell col %d (ink %.2f) ---' % (c, occ[row, c]))
        for yy in range(0, pitch, max(1, pitch // 16)):
            line = ''
            for xx in range(0, pitch, max(1, pitch // 16)):
                line += '#' if cell[yy, xx] != bg else ' '
            print(line)
for pid, sub in [(361, 0), (361, 1), (361, 2), (361, 3), (45, 59), (45, 4), (45, 17)]:
    show_textures(pid, sub)
    print()

def probe(pid, sub, tex=0):
    b = nested_blob(pid, sub)
    g = parse_gxt(b)
    e = g['ents'][tex]
    idx = idx_of(b, e)
    w, h = (e['w'], e['h'])
    print('### n%d.%d tex%d %dx%d  (ink means idx>0)' % (pid, sub, tex, w, h))
    for pitch in (16, 24, 32, 48):
        if w % pitch or h % pitch:
            print('  pitch%d skip (not divisible %dx%d)' % (pitch, w, h))
            continue
        cols = w // pitch
        rows = h // pitch
        occ = np.zeros((rows, cols))
        mx = np.zeros((rows, cols))
        for ry in range(rows):
            for rx in range(cols):
                cell = idx[ry * pitch:(ry + 1) * pitch, rx * pitch:(rx + 1) * pitch]
                occ[ry, rx] = (cell > 0).mean()
                mx[ry, rx] = cell.max()
        inkcells = int((occ > 0.01).sum())
        print('  pitch%d -> %dx%d cells, inked=%d, maxIdxAvg=%.1f' % (pitch, cols, rows, inkcells, mx.mean()))
        for ry in range(rows):
            line = ''
            for rx in range(cols):
                v = occ[ry, rx]
                line += '#' if v > 0.02 else '.' if v > 0.005 else ' '
            print('   %2d|%s' % (ry, line))
    print()
probe(361, 0)
probe(361, 2)
probe(45, 59)
print('\n=========== RENDER n45.17 (pitch 16) ===========')
render_row(45, 17, 0, 16, 0, 12)
print('\n=========== RENDER n45.4 (pitch 8) ===========')
render_row(45, 4, 0, 8, 0, 23)
