"""判别器：若图集按码序排列，则平假名区 129..211 的「浊点对」应几乎相同。
对多种 unswizzle 变体 + 起始偏移 S 全扫，找最高分。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_7b12aaf347')
d = open(W + 'ar999_0000.bin', 'rb').read()
e = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(e):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
PIX = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8)
Wd, Hd = (512, 872)
idx = np.arange(Wd * Hd)
Y = idx // Wd
X = idx % Wd

def unswiz(bw, bh, order='row'):
    nbx = Wd // bw
    nby = Hd // bh
    bx = X // bw
    by = Y // bh
    if order == 'row':
        blk = by * nbx + bx
    else:
        blk = bx * nby + by
    o = blk * (bw * bh) + Y % bh * bw + X % bw
    if o.max() >= len(PIX):
        return None
    return PIX[o].reshape(Hd, Wd)
DAK = [(10, 11), (12, 13), (14, 15), (16, 17), (18, 19), (20, 21), (22, 23), (24, 25), (26, 27), (28, 29), (30, 31), (32, 33), (35, 36), (37, 38), (39, 40), (47, 48), (50, 51), (53, 54), (56, 57), (59, 60)]
HIRA_START = 129

def norms(img):
    ink = img >= 96
    cells = ink.reshape(109, 8, 64, 8).transpose(0, 2, 1, 3).reshape(109 * 64, 8, 8)
    out = []
    for m in cells:
        ys, xs = np.where(m)
        if len(ys) == 0:
            out.append(None)
            continue
        sub = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.float32)
        H, Wd2 = sub.shape
        acc = np.zeros((8, 8), dtype=np.float32)
        for yy in range(8):
            y0 = int(yy * H / 8)
            y1 = max(y0 + 1, int((yy + 1) * H / 8))
            for xx in range(8):
                x0 = int(xx * Wd2 / 8)
                x1 = max(x0 + 1, int((xx + 1) * Wd2 / 8))
                acc[yy, xx] = sub[y0:y1, x0:x1].mean()
        v = acc.reshape(-1)
        v = v - v.mean()
        n = np.linalg.norm(v)
        out.append(v / n if n > 1e-06 else None)
    return out

def sim(a, b):
    x, y = (NM[a], NM[b])
    if x is None or y is None:
        return 0.0
    return float(np.dot(x, y))
results = []
for bw, bh in [(32, 8), (16, 8), (8, 8), (64, 8), (32, 16), (16, 16), (8, 16)]:
    for order in ('row', 'col'):
        img = unswiz(bw, bh, order)
        if img is None:
            continue
        NM = norms(img)
        for S in range(0, 1200, 1):
            sc = 0.0
            for a, b in DAK:
                sc += sim(S + HIRA_START + a, S + HIRA_START + b)
            results.append((sc, bw, bh, order, S))
results.sort(reverse=True)
print('bw x bh order  S     score(浊点对 20 组，满分 20)')
for sc, bw, bh, order, S in results[:14]:
    print('%2d x %-2d %-5s %5d  %.2f' % (bw, bh, order, S, sc))
print('...worst:', round(results[-1][0], 2))
