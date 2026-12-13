"""Render decoded Haruka1 GT1G font atlas pages to PNG contact sheets.
Decode: DXT5 blocks (input order) + global Morton de-swizzle WITH transpose.
Cells are 16x16; page is 256x256. We render each page as a 16x16 grid.
Also renders the 8 unknown-code candidate cells under code-ordering hypothesis.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, json
sys.path.insert(0, _ptp_config.value('input_217135351e'))
from cdar import CDAR
import numpy as np
from PIL import Image, ImageDraw
cd = CDAR(_ptp_config.value('input_b6bee3c25f'))
SINGLES = []
for i in range(cd.count):
    try:
        raw = cd.raw(i)
        d2 = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if d2[:4] == b'GT1G':
        _, _, tc, _, _ = struct.unpack_from('<IIIII', d2, 8)
        if tc == 1:
            SINGLES.append(i)
assert len(SINGLES) == 39

def decode_dxt5(data, w, h):
    img = np.zeros((h, w, 4), np.uint8)
    pos = 0
    for by in range(h // 4):
        for bx in range(w // 4):
            blk = data[pos:pos + 16]
            pos += 16
            a0, a1 = (blk[0], blk[1])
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
                img[by * 4 + ly, bx * 4 + lx] = cols[ci] + (al[ai],)
    return img

def mdec(j):
    col = row = 0
    i = 0
    while j > 0:
        if i % 2 == 0:
            col |= (j & 1) << i // 2
        else:
            row |= (j & 1) << i // 2
        j >>= 1
        i += 1
    return (col, row)

def decode_page(eid, transpose=True):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    _, dataOff, tc, _, _ = struct.unpack_from('<IIIII', d, 8)
    offs = struct.unpack_from('<I', d, dataOff)[0]
    eo = dataOff + offs
    mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
    w = 1 << (dim & 15)
    h = 1 << ((dim & 240) >> 4)
    p = eo + 8
    if extHdr > 0:
        p += struct.unpack_from('<I', d, p)[0]
    nb = w // 4 * (h // 4)
    data = d[p:p + nb * 16]
    rawblocks = [data[i * 16:i * 16 + 16] for i in range(nb)]
    bw, bh = (w // 4, h // 4)
    full = np.zeros((h, w, 4), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        col, row = mdec(by * bw + bx)
        if transpose:
            src = col * bw + row
        else:
            src = row * bw + col
        full[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4] = decode_dxt5.__wrapped__ if False else None
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        col, row = mdec(by * bw + bx)
        src = col * bw + row if transpose else row * bw + col
        blk = rawblocks[src]
        a0, a1 = (blk[0], blk[1])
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
            full[by * 4 + ly, bx * 4 + lx] = cols[ci] + (al[ai],)
    return full

def contact_sheet(page_list, outpath, scale=24, gap=2, bg=30):
    W = 16 * (scale + gap) + gap
    H = len(page_list) * (16 * (scale + gap) + gap)
    img = Image.new('L', (W, H), bg)
    for pi, pageimg in enumerate(page_list):
        base_y = pi * (16 * (scale + gap) + gap) + gap
        lum = pageimg[:, :, 0]
        for ci in range(256):
            cy, cc = (ci // 16, ci % 16)
            cell = lum[cy * 16:cy * 16 + 16, cc * 16:cc * 16 + 16]
            cim = Image.fromarray((cell > 110).astype(np.uint8) * 255).resize((scale, scale), Image.NEAREST)
            x = gap + cc * (scale + gap)
            y = base_y + cy * (scale + gap)
            img.paste(cim, (x, y))
    img.save(outpath)
    return outpath
if __name__ == '__main__':
    pages = [decode_page(SINGLES[k]) for k in range(39)]
    p0 = pages[0]
    contact_sheet([p0], _ptp_config.value('input_3fe0333a7e'), scale=28, gap=2)
    print('wrote page0_contact.png')
    contact_sheet(pages, _ptp_config.value('input_8581608c11'), scale=10, gap=1)
    print('wrote atlas_all.png (39 pages)')
    codes = [91, 93, 97, 98, 99, 100, 101, 102]
    lum = p0[:, :, 0]
    sc = 64
    gap = 8
    strip = Image.new('L', (len(codes) * (sc + gap) + gap, sc + gap + 16), 255)
    d = ImageDraw.Draw(strip)
    for i, c in enumerate(codes):
        cy, cc = (c % 256 // 16, c % 256 % 16)
        cell = lum[cy * 16:cy * 16 + 16, cc * 16:cc * 16 + 16]
        cim = Image.fromarray((cell > 110).astype(np.uint8) * 255).resize((sc, sc), Image.NEAREST)
        x = gap + i * (sc + gap)
        y = gap
        strip.paste(cim, (x, y))
        d.text((x + sc // 2 - 8, y + sc + 2), '0x%02x' % c, fill=0)
    strip.save(_ptp_config.value('input_3d75c64a75'))
    print('wrote candidate_codes.png')
