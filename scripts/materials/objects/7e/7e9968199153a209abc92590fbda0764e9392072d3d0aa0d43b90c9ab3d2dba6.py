"""在汉字区检索「形状可唯一判定」的锚点字，用它反推字库排序。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np
IDX = np.load('IDX.npy')
B = IDX[:109 * 8, :512].reshape(109, 8, 64, 8).transpose(0, 2, 1, 3)[:, :, :7, :7] > 90

def g(cell):
    return B[cell // 64, cell % 64]

def show(cell):
    print('cell=%d gi=%d r%dc%d' % (cell, cell - 132, cell // 64, cell % 64))
    for row in g(cell):
        print('   ', ''.join(('#' if v else '.' for v in row)))

def rows_of(b):
    return [i for i in range(7) if b[i].sum() > 0]

def cols_of(b):
    return [j for j in range(7) if b[:, j].sum() > 0]

def detect(cell):
    b = g(cell)
    n = int(b.sum())
    if n < 3:
        return None
    rr = rows_of(b)
    cc = cols_of(b)
    rowfull = [i for i in rr if b[i].sum() >= 6]
    colfull = [j for j in cc if b[:, j].sum() >= 6]
    if len(rr) <= 5 and len(rowfull) == len(rr) and (len(cc) >= 6) and (len(colfull) == 0):
        return {1: '一', 2: '二', 3: '三'}.get(len(rowfull))
    if len(rowfull) == 1 and len(colfull) == 1 and (n <= 15):
        return '十?'
    if len(rr) >= 5 and len(cc) >= 5:
        r0, r1, c0, c1 = (min(rr), max(rr), min(cc), max(cc))
        if r1 - r0 == len(rr) - 1 and c1 - c0 == len(cc) - 1:
            inner = b[r0 + 1:r1, c0 + 1:c1]
            ir = [i for i in range(inner.shape[0]) if inner[i].sum() >= inner.shape[1] - 1]
            return {0: '口?', 1: '日?', 2: '目?'}.get(len(ir))
    return None
found = {}
for cell in range(512, 109 * 64):
    t = detect(cell)
    if t:
        found.setdefault(t, []).append(cell)
for t in sorted(found):
    print('%-4s n=%2d : %s' % (t, len(found[t]), ' '.join(('g%d' % (c - 132) for c in found[t]))))
print()
for t in ['一', '二', '三', '十?', '口?', '日?', '目?']:
    for c in found.get(t, [])[:6]:
        show(c)
