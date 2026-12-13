"""建立「码下标 gi -> 字符」的真值表（假名区），并打印对应 cell 点阵。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np
tbl = []
for lead in list(range(129, 160)) + list(range(224, 253)):
    for trail in range(64, 253):
        if trail == 127:
            continue
        try:
            s = bytes([lead, trail]).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append(s)
print('tbl len', len(tbl))
OFF = 80
CELLBASE = 132
IDX = np.load('IDX.npy')

def glyph(cell):
    r, c = divmod(cell, 64)
    return IDX[r * 8:r * 8 + 7, c * 8:c * 8 + 7].astype(np.float32)

def art(g, th=100):
    return [''.join(('#' if v >= th else '+' if v >= 40 else '.' for v in row)) for row in g]
if __name__ == '__main__':
    import sys
    gi0, gi1 = (int(sys.argv[1]), int(sys.argv[2]))
    for gi in range(gi0, gi1 + 1):
        j = gi + OFF
        ch = tbl[j] if 0 <= j < len(tbl) else '?'
        cell = gi + CELLBASE
        print('gi=%4d code=%02X%02X cell=%4d r%dc%d %s' % (gi, 129 + gi // 256, gi % 256, cell, cell // 64, cell % 64, ch))
        for line in art(glyph(cell)):
            print('   ', line)
