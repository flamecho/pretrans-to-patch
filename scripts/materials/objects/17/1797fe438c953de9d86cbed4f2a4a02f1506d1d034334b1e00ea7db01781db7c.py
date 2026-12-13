raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_82c99ff0ae'))
from cdar import CDAR
from PIL import Image
import numpy as np
cd = CDAR(_ptp_config.value('input_e0d4508875'))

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
        out.append(dict(t=t, fmt=fmt, w=w, h=h, mip=mipUnk >> 4, dataPos=p))
    return out

def decode_dxt5(data, w, h):
    img = np.zeros((h, w, 4), dtype=np.uint8)
    pos = 0
    for by in range(h // 4):
        for bx in range(w // 4):
            block = data[pos:pos + 16]
            pos += 16
            a0, a1 = (block[0], block[1])
            aBits = int.from_bytes(block[2:8], 'little')
            if a0 > a1:
                alpha = [a0, a1, (6 * a0 + a1) // 7, (5 * a0 + 2 * a1) // 7, (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7, (2 * a0 + 5 * a1) // 7, (a0 + 6 * a1) // 7]
            else:
                alpha = [a0, a1, (4 * a0 + a1) // 5, (3 * a0 + 2 * a1) // 5, (2 * a0 + 3 * a1) // 5, (a0 + 4 * a1) // 5, 0, 255]
            c0 = struct.unpack_from('<H', block, 8)[0]
            c1 = struct.unpack_from('<H', block, 10)[0]

            def rgb565(v):
                return ((v >> 11 & 31) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
            c0r, c0g, c0b = rgb565(c0)
            c1r, c1g, c1b = rgb565(c1)
            if c0 > c1:
                colors = [(c0r, c0g, c0b), (c1r, c1g, c1b), ((2 * c0r + c1r) // 3, (2 * c0g + c1g) // 3, (2 * c0b + c1b) // 3), ((c0r + 2 * c1r) // 3, (c0g + 2 * c1g) // 3, (c0b + 2 * c1b) // 3)]
            else:
                colors = [(c0r, c0g, c0b), (c1r, c1g, c1b), ((c0r + c1r) // 2, (c0g + c1g) // 2, (c0b + c1b) // 2), (0, 0, 0)]
            cBits = struct.unpack_from('<I', block, 12)[0]
            for i in range(16):
                lx = i & 3
                ly = i >> 2
                ai = aBits >> 3 * i & 7
                ci = cBits >> 2 * i & 3
                r, g, b2 = colors[ci]
                img[by * 4 + ly, bx * 4 + lx] = (r, g, b2, alpha[ai])
    return img

def unswizzle_blocks(img, w, h):
    """block-level Morton: file block j -> row from even bits, col from odd bits"""
    bw, bh = (w // 4, h // 4)
    nbits = max(bw, bh).bit_length()
    out = np.zeros_like(img)
    j = 0
    for j in range(bw * bh):
        col = 0
        row = 0
        for i in range(2 * nbits):
            jb = j >> i & 1
            if i % 2 == 0:
                row |= jb << i // 2
            else:
                col |= jb << i // 2
        if col < bw and row < bh:
            out[row * 4:(row + 1) * 4, col * 4:(col + 1) * 4] = img[j // bw * 4:(j // bw + 1) * 4, j % bw * 4:(j % bw + 1) * 4]
    return out

def render_entry(eid, tex_idx, outpath):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[tex_idx]
    w, h = (it['w'], it['h'])
    nblocks = w // 4 * (h // 4)
    data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
    img = decode_dxt5(data, w, h)
    img = unswizzle_blocks(img, w, h)
    Image.fromarray(img[:, :, 3], 'L').save(outpath)
    return (w, h)
if __name__ == '__main__':
    import collections
    singles = []
    for i in range(cd.count):
        try:
            raw = cd.raw(i)
            d2 = zlib.decompress(raw) if raw[0] == 120 else raw
        except Exception:
            continue
        if d2[:4] == b'GT1G':
            _, _, tc, _, _ = struct.unpack_from('<IIIII', d2, 8)
            if tc == 1:
                singles.append(i)
    print('single-texture GT1G entries:', len(singles), singles[:45])
    for k, eid in enumerate(singles[:6]):
        w, h = render_entry(eid, 0, _ptp_config.value('input_c5d19b3608') % eid)
        print('rendered entry', eid, w, 'x', h)
