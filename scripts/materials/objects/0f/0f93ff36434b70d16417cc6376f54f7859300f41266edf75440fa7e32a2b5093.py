"""G1T (GT1G, Koei Tecmo) reader with Vita swizzle, per Kuriimu2 G1t.cs / VitaSwizzle.cs."""
import struct
import numpy as np
VITA_DXT5 = 18
VITA_DXT1 = 16

def parse(d):
    """Return list of texture dicts."""
    assert d[:4] == b'GT1G', d[:4]
    fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', d, 8)
    offs = struct.unpack_from('<%dI' % texCount, d, dataOffset)
    out = []
    for off in offs:
        p = dataOffset + off
        mipUnk, fmt, dim, z0, swz, u3, u4, extHdr = d[p:p + 8]
        w = 1 << (dim & 15)
        h = 1 << (dim >> 4 & 15)
        mipCount = mipUnk >> 4
        q = p + 8
        if extHdr > 0:
            es = struct.unpack_from('<I', d, q)[0]
            q += es
        out.append(dict(off=off, pos=p, fmt=fmt, dim=dim, w=w, h=h, swz=swz, mipCount=mipCount, extHdr=extHdr, dataStart=q))
    return out

def vita_swizzle_map(w, h, isBlock):
    """Reproduce Kuriimu2 VitaSwizzle: returns list where index=linear point -> Point in swizzled buf."""
    W = w + 3 & ~3
    H = h + 3 & ~3
    bitField = []
    bitStart = 4 if isBlock else 1
    if isBlock:
        bitField += [(1, 0), (2, 0), (0, 1), (0, 2)]
    i = bitStart
    m = min(w, h)
    while i < m:
        bitField += [(0, i), (i, 0)]
        i *= 2
    macroW = 0
    macroH = 0
    for a, b in bitField:
        macroW |= a
        macroH |= b
    macroW += 1
    macroH += 1
    ptsInMacro = macroW * macroH
    widthInTiles = (W + macroW - 1) // macroW
    weights = []
    for bx, by in bitField:
        weights.append((bx, by))
    inv = []
    for pc in range(W * H):
        macroTileCount = pc // ptsInMacro
        macroX = macroTileCount % widthInTiles
        macroY = macroTileCount // widthInTiles
        x = macroX * macroW
        y = macroY * macroH
        bitIndex = 0
        inner = pc % ptsInMacro
        t = inner
        k = 0
        while t > 0 and k < len(weights):
            if t & 1:
                x += weights[k][0]
                y += weights[k][1]
            t >>= 1
            k += 1
        inv.append((x, y))
    return (W, H, inv)

def decode_swizzled_lum(d, ti, chan=0):
    """Decode a DXT5 texture into a luminance array using Vita swizzle."""
    w, h = (ti['w'], ti['h'])
    blocksX = w // 4
    blocksY = h // 4
    W, H, inv = vita_swizzle_map(blocksX, blocksY, True)
    src = d[ti['dataStart']:ti['dataStart'] + blocksX * blocksY * 16]
    lin = np.zeros((blocksY, blocksX, 16), np.uint8)
    for pc in range(blocksX * blocksY):
        bx, by = inv[pc]
        if bx < blocksX and by < blocksY:
            lin[by, bx] = np.frombuffer(src[pc * 16:pc * 16 + 16], np.uint8)
    img = np.zeros((h, w, 4), np.uint8)
    for by in range(blocksY):
        for bx in range(blocksX):
            blk = lin[by, bx]
            a0, a1 = (int(blk[0]), int(blk[1]))
            ab = int.from_bytes(blk[2:8], 'little')
            if a0 > a1:
                al = [a0, a1, (6 * a0 + a1) // 7, (5 * a0 + 2 * a1) // 7, (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7, (2 * a0 + 5 * a1) // 7, (a0 + 6 * a1) // 7]
            else:
                al = [a0, a1, (4 * a0 + a1) // 5, (3 * a0 + 2 * a1) // 5, (2 * a0 + 3 * a1) // 5, (a0 + 4 * a1) // 5, 0, 255]
            c0 = struct.unpack_from('<H', blk, 8)[0]
            c1 = struct.unpack_from('<H', blk, 10)[0]

            def rgb(v):
                return ((v >> 11 & 31) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
            r0, g0, b0 = rgb(c0)
            r1, g1, b1 = rgb(c1)
            if c0 > c1:
                cols = [(r0, g0, b0), (r1, g1, b1), ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3), ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3)]
            else:
                cols = [(r0, g0, b0), (r1, g1, b1), ((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2), (0, 0, 0)]
            cb = struct.unpack_from('<I', blk, 12)[0]
            for i in range(16):
                lx = i & 3
                ly = i >> 2
                ai = ab >> 3 * i & 7
                ci = cb >> 2 * i & 3
                img[by * 4 + ly, bx * 4 + lx, 0:3] = cols[ci]
                img[by * 4 + ly, bx * 4 + lx, 3] = al[ai]
    return img[:, :, chan] if chan < 4 else img
