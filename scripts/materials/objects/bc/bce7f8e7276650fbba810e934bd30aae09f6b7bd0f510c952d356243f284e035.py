raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_063770ae8b'))
from cdar import CDAR
from PIL import Image
import numpy as np
cd = CDAR(_ptp_config.value('input_c57163e9a8'))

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
    """BC3 decode, blocks in raster order -> (h,w,4) RGBA"""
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
                px = bx * 4 + (i & 3)
                py = by * 4 + (i >> 2)
                ai = aBits >> 3 * i & 7
                ci = cBits >> 2 * i & 3
                r, g, b2 = colors[ci]
                img[py, px] = (r, g, b2, alpha[ai])
    return img

def vita_bitfield(w, h, block_enc=True):
    bf = []
    if block_enc:
        bf += [(1, 0), (2, 0), (0, 1), (0, 2)]
        start = 4
    else:
        start = 1
    i = start
    while i < min(w, h):
        bf.append((0, i))
        bf.append((i, 0))
        i *= 2
    return bf

def vita_unswizzle_index(w, h, block_enc=True):
    """for each raster index q of the SOURCE, no — build map: image raster idx -> source raster idx"""
    bf = vita_bitfield(w, h, block_enc)
    mtw = 1
    mth = 1
    for a, b in bf:
        mtw |= a
        mth |= b
    mtw += 0
    tile_w = mtw + 1 if False else None
    ORx = 0
    ORy = 0
    for a, b in bf:
        ORx |= a
        ORy |= b
    MTW = ORx + 1
    MTH = ORy + 1
    pointsInMacro = MTW * MTH
    Wp = w + 3 & ~3
    Hp = h + 3 & ~3
    widthInTiles = (Wp + MTW - 1) // MTW
    N = Wp * Hp
    xbits = [(i, a) for i, (a, b) in enumerate(bf) if a != 0]
    ybits = [(i, b) for i, (a, b) in enumerate(bf) if b != 0]
    src_for_image = np.empty(N, dtype=np.int64)
    for q in range(N):
        mtc = q // pointsInMacro
        mx = mtc % widthInTiles
        my = mtc // widthInTiles
        x = mx * MTW
        y = my * MTH
        for i, c in xbits:
            if q >> i & 1:
                x ^= c
        for i, c in ybits:
            if q >> i & 1:
                y ^= c
        if x < Wp and y < Hp:
            src_for_image[y * Wp + x] = q
    return (src_for_image, Wp, Hp)

def render(eid, t, outpath, inverse=False):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    info = parse_g1t(d)
    it = info[t]
    fmt = it['fmt']
    w = it['w']
    h = it['h']
    nblocks = w // 4 * (h // 4)
    data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
    img = decode_dxt5(data, w, h)
    src_for_image, Wp, Hp = vita_unswizzle_index(w, h, block_enc=True)
    flat = img.reshape(-1, 4)[:Wp * Hp]
    if inverse:
        out = np.empty_like(flat)
        out[src_for_image] = flat
        out = out.reshape(Hp, Wp, 4)
    else:
        out = flat[src_for_image].reshape(Hp, Wp, 4)
    a = out[:h, :w, 3]
    Image.fromarray(a, 'L').save(outpath)
    print('rendered eid', eid, 'tex', t, w, 'x', h, 'inverse' if inverse else 'forward', '->', outpath)
render(481, 0, _ptp_config.value('input_cb5605f1e2'), inverse=True)
render(25, 0, _ptp_config.value('input_8ce034b756'), inverse=True)
