raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_c9159c7477'))
from cdar import CDAR
from PIL import Image
import numpy as np
cd = CDAR(_ptp_config.value('input_1c50a08281'))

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
        out.append(dict(t=t, fmt=fmt, w=w, h=h, dataPos=p))
    return out

def decode_dxt5_blocks(data, w, h, colmajor=False):
    """returns list of 16-pixel np arrays (4x4), one per block, in file order"""
    blocks = []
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
            px = np.zeros((4, 4, 4), dtype=np.uint8)
            for i in range(16):
                if colmajor:
                    lx = i >> 2
                    ly = i & 3
                else:
                    lx = i & 3
                    ly = i >> 2
                ai = aBits >> 3 * i & 7
                ci = cBits >> 2 * i & 3
                r, g, b2 = colors[ci]
                px[ly, lx] = (r, g, b2, alpha[ai])
            blocks.append(px)
    return blocks

def assemble(blocks, w, h, blockmap):
    """blockmap: array mapping file block index -> (bx,by) image block pos"""
    bw, bh = (w // 4, h // 4)
    img = np.zeros((h, w, 4), dtype=np.uint8)
    for j, px in enumerate(blocks):
        bx, by = blockmap[j]
        if bx < bw and by < bh:
            img[by * 4:(by + 1) * 4, bx * 4:(bx + 1) * 4] = px
    return img

def morton_blockmap(bw, bh, row_even=True):
    """file block j -> image (bx,by). Morton over block grid."""
    nbits = max(bw, bh).bit_length()
    bits = 2 * nbits
    bm = []
    for j in range(bw * bh):
        col = 0
        row = 0
        for i in range(bits):
            jb = j >> i & 1
            if row_even:
                if i % 2 == 0:
                    row |= jb << i // 2
                else:
                    col |= jb << i // 2
            elif i % 2 == 0:
                col |= jb << i // 2
            else:
                row |= jb << i // 2
        bm.append((col, row))
    return bm

def linear_blockmap(bw, bh):
    return [(j % bw, j // bw) for j in range(bw * bh)]

def render_variant(eid, t, outpath, blockmap, colmajor=False):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[t]
    w, h = (it['w'], it['h'])
    nblocks = w // 4 * (h // 4)
    data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
    blocks = decode_dxt5_blocks(data, w, h, colmajor)
    img = assemble(blocks, w, h, blockmap)
    Image.fromarray(img[:, :, 3], 'L').save(outpath)
w_, h_ = (None, None)
raw = cd.raw(481)
d = zlib.decompress(raw) if raw[0] == 120 else raw
info = parse_g1t(d)
it = info[0]
w_, h_ = (it['w'], it['h'])
bw, bh = (w_ // 4, h_ // 4)
print('tex0', w_, h_, 'blocks', bw, bh)
render_variant(481, 0, _ptp_config.value('input_d656d8acd2'), linear_blockmap(bw, bh))
render_variant(481, 0, _ptp_config.value('input_38a333be62'), morton_blockmap(bw, bh, True))
render_variant(481, 0, _ptp_config.value('input_fa761e599e'), morton_blockmap(bw, bh, False))
render_variant(481, 0, _ptp_config.value('input_46c954187a'), linear_blockmap(bw, bh), colmajor=True)
render_variant(481, 0, _ptp_config.value('input_f4b171dce6'), morton_blockmap(bw, bh, True), colmajor=True)
render_variant(481, 0, _ptp_config.value('input_fbf58aa97b'), morton_blockmap(bw, bh, False), colmajor=True)
print('done')
