raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_d665055573'))
from cdar import CDAR
from PIL import Image
import numpy as np
cd = CDAR(_ptp_config.value('input_ab0e693b3b'))

def parse_gxt(b):
    if b[:4] != b'GXT\x00':
        return None
    version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    entries = []
    for i in range(texCount):
        eo = 32 + 32 * i
        dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, eo)
        entries.append(dict(dataOff=dOff, dataSize=dSize, palIdx=palIdx, typ=typ, fmt=fmt, w=w, h=h, mip=mip))
    return dict(version=version, texCount=texCount, dataOffset=dataOffset, dataSize=dataSize, p4c=p4c, p8c=p8c, entries=entries)

def render_gxt(b, g, ei, outpath):
    e = g['entries'][ei]
    w, h = (e['w'], e['h'])
    fmt = e['fmt'] & 4278190080
    data = b[e['dataOff']:e['dataOff'] + e['dataSize']]
    p8off = g['dataOffset'] + g['dataSize'] - g['p8c'] * 1024
    p4off = p8off - g['p4c'] * 64
    if fmt == 2499805184:
        paloff = p8off + e['palIdx'] * 1024
        pal = np.frombuffer(b[paloff:paloff + 1024], dtype=np.uint8).reshape(256, 4)
        idx = np.frombuffer(data, dtype=np.uint8).reshape(h, w)
        img = pal[idx]
    elif fmt == 2483027968:
        paloff = p4off + e['palIdx'] * 64
        pal = np.frombuffer(b[paloff:paloff + 64], dtype=np.uint8).reshape(16, 4)
        arr = np.frombuffer(data, dtype=np.uint8)
        lo = arr & 15
        hi = arr >> 4
        inter = np.empty(arr.size * 2, dtype=np.uint8)
        inter[0::2] = hi
        inter[1::2] = lo
        idx = inter.reshape(h, w)
        img = pal[idx]
    elif fmt == 2231369728:
        img = decode_dxt1(data, w, h)
    else:
        raise ValueError('fmt %08x' % fmt)
    Image.fromarray(img[:, :, 3], 'L').save(outpath)
    Image.fromarray(img[:, :, :3], 'RGB').save(outpath + '.rgb.png')
    return img

def decode_dxt1(data, w, h):
    img = np.zeros((h, w, 4), dtype=np.uint8)
    pos = 0
    for by in range(h // 4):
        for bx in range(w // 4):
            blk = data[pos:pos + 8]
            pos += 8
            c0 = struct.unpack_from('<H', blk, 0)[0]
            c1 = struct.unpack_from('<H', blk, 2)[0]

            def rgb565(v):
                return ((v >> 11 & 31) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
            r0, g0, b0 = rgb565(c0)
            r1, g1, b1 = rgb565(c1)
            if c0 > c1:
                cols = [(r0, g0, b0, 255), (r1, g1, b1, 255), ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255), ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255)]
            else:
                cols = [(r0, g0, b0, 255), (r1, g1, b1, 255), ((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255), (0, 0, 0, 0)]
            bits = struct.unpack_from('<I', blk, 4)[0]
            for i in range(16):
                lx = i & 3
                ly = i >> 2
                img[by * 4 + ly, bx * 4 + lx] = cols[bits >> 2 * i & 3]
    return img
if __name__ == '__main__':
    cands = []
    hist = collections.Counter()
    for i in range(cd.count):
        try:
            raw = cd.raw(i)
            d = zlib.decompress(raw) if raw[0] == 120 else raw
        except Exception:
            continue
        g = parse_gxt(d)
        if not g:
            continue
        for e in g['entries']:
            f = e['fmt'] & 4278190080
            hist[f >> 24, e['w'], e['h']] += 1
            if f in (2483027968, 2499805184) and min(e['w'], e['h']) >= 96:
                cands.append((i, e['w'], e['h'], f >> 24, e['dataSize']))
    print('GXT (w,h,fmt) histogram (top 30):')
    for k, v in hist.most_common(30):
        print('  fmt=%x %dx%d : %d' % (k[0], k[1], k[2], v))
    print('\nI4/I8 candidates >=96px:')
    for c in cands[:40]:
        print('  entry %d  %dx%d fmt=%x size=%d' % c)
    print('  total candidates:', len(cands))
