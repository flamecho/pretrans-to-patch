raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_1121a91d99'))
from cdar import CDAR
from PIL import Image
import numpy as np
cd = CDAR(_ptp_config.value('input_5f8afc3123'))

def parse_g1t(b):
    fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', b, 8)
    offs = struct.unpack_from('<%dI' % texCount, b, dataOffset)
    out = []
    for t in range(texCount):
        eo = dataOffset + offs[t]
        mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = b[eo:eo + 8]
        p = eo + 8
        if extHdr > 0:
            extSize = struct.unpack_from('<I', b, p)[0]
            p += extSize
        w = 1 << (dim & 15)
        h = 1 << ((dim & 240) >> 4)
        out.append(dict(t=t, fmt=fmt, w=w, h=h, mip=mipUnk >> 4, swizzle=swizzle, dataPos=p))
    return out

def decode_dxt5(data, w, h):
    img = np.zeros((h, w, 4), dtype=np.uint8)
    bw, bh = (w // 4, h // 4)
    pos = 0
    for by in range(bh):
        for bx in range(bw):
            block = data[pos:pos + 16]
            pos += 16
            a0, a1 = (block[0], block[1])
            aBits = int.from_bytes(block[2:8], 'little')
            alpha = [0] * 8
            if a0 > a1:
                alpha = [a0, a1, (6 * a0 + 1 * a1) // 7, (5 * a0 + 2 * a1) // 7, (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7, (2 * a0 + 5 * a1) // 7, (1 * a0 + 6 * a1) // 7]
            else:
                alpha = [a0, a1, (4 * a0 + 1 * a1) // 5, (3 * a0 + 2 * a1) // 5, (2 * a0 + 3 * a1) // 5, (1 * a0 + 4 * a1) // 5, 0, 255]
            aIdx = [aBits >> 3 * i & 7 for i in range(16)]
            c0 = struct.unpack_from('<H', block, 8)[0]
            c1 = struct.unpack_from('<H', block, 10)[0]

            def rgb565(v):
                return ((v >> 11 & 31) << 3, (v >> 5 & 63) << 2, (v & 31) << 3)
            c0r, c0g, c0b = rgb565(c0)
            c1r, c1g, c1b = rgb565(c1)
            if c0 > c1:
                colors = [(c0r, c0g, c0b), (c1r, c1g, c1b), ((2 * c0r + c1r) // 3, (2 * c0g + c1g) // 3, (2 * c0b + c1b) // 3), ((c0r + 2 * c1r) // 3, (c0g + 2 * c1g) // 3, (c0b + 2 * c1b) // 3)]
            else:
                colors = [(c0r, c0g, c0b), (c1r, c1g, c1b), ((c0r + c1r) // 2, (c0g + c1g) // 2, (c0b + c1b) // 2), (0, 0, 0)]
            cBits = struct.unpack_from('<I', block, 12)[0]
            cIdx = [cBits >> 2 * i & 3 for i in range(16)]
            for i in range(16):
                px = bx * 4 + i % 4
                py = by * 4 + i // 4
                r, g, bch = colors[cIdx[i]]
                img[py, px, 0] = r
                img[py, px, 1] = g
                img[py, px, 2] = bch
                img[py, px, 3] = alpha[aIdx[i]]
    return img

def render(eid, t, outpath):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[t]
    fmt = it['fmt']
    w = it['w']
    h = it['h']
    data = d[it['dataPos']:it['dataPos'] + (w * h * 8 // 8 if fmt in (8, 18) else w * h * 4)]
    if fmt in (18, 8):
        img = decode_dxt5(data, w, h)
    else:
        raise ValueError('fmt ' + hex(fmt))
    a = img[:, :, 3]
    Image.fromarray(a, 'L').save(outpath)
    Image.fromarray(img[:, :, :3], 'RGB').save(outpath + '.rgb.png')
    print('rendered eid', eid, 'tex', t, w, 'x', h, 'alpha range', a.min(), a.max(), '->', outpath)
render(481, 0, _ptp_config.value('input_df6537df14'))
render(25, 0, _ptp_config.value('input_59da8d4f64'))
