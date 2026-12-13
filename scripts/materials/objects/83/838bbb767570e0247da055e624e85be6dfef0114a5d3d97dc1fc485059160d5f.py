"""在汉字区(cell>=512, gi>=380)扫描「极简笔画」字形指纹，用于定位排序规则。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np
IDX = np.load('IDX.npy')
G = IDX[:109 * 8, :512].reshape(109, 8, 64, 8).transpose(0, 2, 1, 3).reshape(109, 64, 64)
BIN = (G.reshape(109, 64, 8, 8) > 90)[:, :, :7, :7]

def art(b):
    return [''.join(('#' if v else '.' for v in row)) for row in b]

def classify(b):
    """返回简易形态标签"""
    n = int(b.sum())
    rows = b.sum(axis=1)
    cols = b.sum(axis=0)
    nzr = int((rows > 0).sum())
    nzc = int((cols > 0).sum())
    if n == 0:
        return 'EMPTY'
    if nzr == 1 and nzc >= 4:
        return '横一'
    if nzc == 1 and nzr >= 4:
        return '竖丨'
    if nzr <= 2 and nzc >= 4 and (n <= 14):
        return '横二'
    if n <= 5:
        return '极少(%d)' % n
    return None
hits = {}
for cell in range(512, 109 * 64):
    b = BIN[cell // 64, cell % 64]
    t = classify(b)
    if t:
        hits.setdefault(t, []).append(cell)
for t in sorted(hits):
    cs = hits[t][:40]
    print('%-8s n=%d  cells(前40): %s' % (t, len(hits[t]), ' '.join(('c%d/g%d' % (c, c - 132) for c in cs))))
print()
for t in ['横一', '横二', '竖丨', '极少(1)', '极少(2)', '极少(3)', '极少(4)', '极少(5)']:
    for c in hits.get(t, [])[:8]:
        print('%s  cell=%d gi=%d r%dc%d' % (t, c, c - 132, c // 64, c % 64))
        for line in art(BIN[c // 64, c % 64]):
            print('    ', line)
