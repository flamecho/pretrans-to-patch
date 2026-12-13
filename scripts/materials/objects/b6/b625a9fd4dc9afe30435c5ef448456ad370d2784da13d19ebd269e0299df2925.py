"""测试汉字区是否「按部首/字形聚类排序」：比较相邻格相似度 vs 随机对。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np
IDX = np.load('IDX.npy')
B = IDX[:109 * 8, :512].reshape(109, 8, 64, 8).transpose(0, 2, 1, 3)
B = B[:, :, :7, :7].astype(np.float32) / 255.0
N = 109 * 64

def flat(cell):
    return B[cell // 64, cell % 64].ravel()

def cos(a, b):
    na, nb = (np.linalg.norm(a), np.linalg.norm(b))
    if na < 1e-06 or nb < 1e-06:
        return 0.0
    return float(a @ b / (na * nb))
rng = np.random.default_rng(0)
for lo, hi, name in [(512, 6976, '汉字区'), (261, 431, '假名区')]:
    cells = [c for c in range(lo, hi) if flat(c).sum() > 0.5]
    adj = [cos(flat(cells[i]), flat(cells[i + 1])) for i in range(len(cells) - 1)]
    rnd = [cos(flat(cells[rng.integers(len(cells))]), flat(cells[rng.integers(len(cells))])) for _ in range(4000)]
    print('%s: n=%d  相邻均值=%.4f  随机均值=%.4f  比值=%.3f' % (name, len(cells), np.mean(adj), np.mean(rnd), np.mean(adj) / np.mean(rnd)))
    top1 = 0
    tot = 0
    for i in range(len(cells) - 2):
        q = flat(cells[i + 1])
        sims = [cos(q, flat(cells[i])), cos(q, flat(cells[i + 2]))]
        tot += 1
        if sims[0] > sims[1]:
            top1 += 1
    print('   相邻 vs 隔一格 相似度胜出率 = %.3f' % (top1 / max(tot, 1)))
