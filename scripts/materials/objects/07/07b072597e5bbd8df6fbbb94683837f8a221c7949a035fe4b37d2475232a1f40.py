"""生成供人工判读的字形对照表。用法: sheet2.py gi0 gi1 [cols] [scale]
每格放大显示，下方标 gi 与 r/c。输出 sheet_gi{gi0}-{gi1}.png
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_70df1c80c7')
IDX = np.load(W + 'IDX.npy')
G = IDX[:109 * 8, :512].reshape(109, 8, 64, 8).transpose(0, 2, 1, 3)[:, :, :7, :7].astype(np.float32) / 255.0
CELLBASE = 132

def main():
    gi0, gi1 = (int(sys.argv[1]), int(sys.argv[2]))
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    S = int(sys.argv[4]) if len(sys.argv) > 4 else 14
    gis = list(range(gi0, gi1 + 1))
    rows = (len(gis) + cols - 1) // cols
    PAD, LAB = (6, 22)
    bw, bh = (7 * S + 2 * PAD, 7 * S + 2 * PAD + LAB)
    im = Image.new('RGB', (cols * bw, rows * bh), (255, 255, 255))
    dr = ImageDraw.Draw(im)
    try:
        fnt = ImageFont.truetype(_ptp_config.value('input_0f51e5cdd6'), 15)
    except Exception:
        fnt = None
    for k, gi in enumerate(gis):
        c = gi + CELLBASE
        g = G[c // 64, c % 64]
        bx, by = (k % cols * bw, k // cols * bh)
        dr.rectangle([bx + 1, by + 1, bx + bw - 2, by + bh - 2], outline=(200, 200, 200))
        gray = (255 - g * 255).clip(0, 255).astype(np.uint8)
        gi_im = Image.fromarray(gray, 'L').resize((7 * S, 7 * S), Image.NEAREST)
        im.paste(gi_im, (bx + PAD, by + PAD))
        if fnt:
            dr.text((bx + 3, by + PAD + 7 * S + 2), 'g%d r%dc%d' % (gi, c // 64, c % 64), fill=(190, 0, 0), font=fnt)
    fn = W + 'sheet_gi%d-%d.png' % (gi0, gi1)
    im.save(fn)
    print('saved', fn, im.size)
main()
