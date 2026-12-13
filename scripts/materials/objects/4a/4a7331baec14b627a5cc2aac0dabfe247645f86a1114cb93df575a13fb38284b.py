raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_e8b0f4a61d'))
sys.path.insert(0, _ptp_config.value('input_25a95c5772'))
from cdar import CDAR
from PIL import Image, ImageDraw
import numpy as np
from g1t_final import parse_g1t, decode_dxt5, unswizzle_blocks
cd = CDAR(_ptp_config.value('input_5a0ad7401b'))
raw = cd.raw(481)
d = zlib.decompress(raw) if raw[0] == 120 else raw
info = parse_g1t(d)
print('textures:', len(info))
cols = 11
cell = 140
rows = (len(info) + cols - 1) // cols
sheet = Image.new('L', (cols * cell, rows * (cell + 14)), 40)
dr = ImageDraw.Draw(sheet)
for t, it in enumerate(info):
    w, h = (it['w'], it['h'])
    nblocks = w // 4 * (h // 4)
    if it['fmt'] in (18, 8):
        data = d[it['dataPos']:it['dataPos'] + nblocks * 16]
        img = decode_dxt5(data, w, h)
        img = unswizzle_blocks(img, w, h)
        a = img[:, :, 3]
    else:
        print('tex', t, 'unhandled fmt', hex(it['fmt']))
        continue
    th = Image.fromarray(a, 'L').resize((cell - 8, int((cell - 8) * h / w)) if h >= w else (int((cell - 8) * w / h), cell - 8))
    gx = t % cols * cell
    gy = t // cols * (cell + 14)
    sheet.paste(th, (gx + 4, gy + 4))
    dr.text((gx + 4, gy + cell - 8), 'tex%d %dx%d' % (t, w, h), fill=200)
sheet.save(_ptp_config.value('input_f91c1f1594'))
print('saved contact_481.png', sheet.size)
