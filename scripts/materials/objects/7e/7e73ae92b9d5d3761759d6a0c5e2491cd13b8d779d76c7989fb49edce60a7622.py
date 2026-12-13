raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('out1/Font0.gim', 'rb').read()
start = len(d) - 131072
print('start guess', hex(start), 'head:', d[start - 16:start].hex())
pix = d[start:start + 131072]
W, H = (512, 256)
for cell in (16,):
    cols = W // cell
    rows = H // cell
    print('cell', cell, '->', cols, 'x', rows, '=', cols * rows, 'cells')
    inks = []
    for r in range(rows):
        row = []
        for c in range(cols):
            ink = 0
            for y in range(cell):
                base = (r * cell + y) * W + c * cell
                for x in range(cell):
                    if pix[base + x]:
                        ink += 1
            row.append(ink)
        inks.append(row)
    for r in range(min(6, rows)):
        print('r%02d' % r, ' '.join(('%3d' % v for v in inks[r][:24])))
