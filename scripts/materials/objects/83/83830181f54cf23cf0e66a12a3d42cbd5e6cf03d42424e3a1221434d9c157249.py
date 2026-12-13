"""在图集中搜索平假名段：用「浊点对(か/が 等 20 组) + 小假名对(ぁ/あ 等)」的
归一化形状相似度做指纹扫描。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_31bef4fc00')
d = open(W + 'ar999_0000.bin', 'rb').read()
e = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(e):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
px = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8)
Wd, Hd = (512, 872)
i = np.arange(Wd * Hd)
y = i // Wd
x = i % Wd
rb = Wd // 32
bb = 32 * 8
o2 = (y // 8 * rb + x // 32) * bb + y % 8 * 32 + x % 32
img = px[o2].reshape(Hd, Wd) >= 96
N = 64 * 109

def cellmask(k):
    r, c = (k // 64, k % 64)
    return img[r * 8:r * 8 + 8, c * 8:c * 8 + 8].copy()

def norm(k):
    m = cellmask(k)
    ys, xs = np.where(m)
    if len(ys) == 0:
        return None
    sub = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.float32)
    H, Wd2 = sub.shape
    out = np.zeros((8, 8), dtype=np.float32)
    for yy in range(8):
        y0 = int(yy * H / 8)
        y1 = max(y0 + 1, int((yy + 1) * H / 8))
        for xx in range(8):
            x0 = int(xx * Wd2 / 8)
            x1 = max(x0 + 1, int((xx + 1) * Wd2 / 8))
            out[yy, xx] = sub[y0:y1, x0:x1].mean()
    v = out.reshape(-1)
    v = v - v.mean()
    n = np.linalg.norm(v)
    return v / n if n > 1e-06 else None
NM = [norm(k) for k in range(N)]

def sim(a, b):
    x = NM[a]
    y = NM[b]
    if x is None or y is None:
        return 0.0
    return float(np.dot(x, y))
HIRA = _ptp_config.value('text_data_2cd66aad85')
DAK = [(10, 11), (12, 13), (14, 15), (16, 17), (18, 19), (20, 21), (22, 23), (24, 25), (26, 27), (28, 29), (30, 31), (32, 33), (35, 36), (37, 38), (39, 40), (47, 48), (50, 51), (53, 54), (56, 57), (59, 60), (46, 47), (49, 50), (52, 53), (55, 56), (58, 59)]
SMALL = [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9), (34, 35), (66, 67), (68, 69), (70, 71), (77, 78)]
print('gojūon len', len(HIRA), 'pairs', len(DAK) + len(SMALL))
best = []
for s in range(0, N - len(HIRA)):
    sc = 0.0
    for a, b in DAK:
        sc += sim(s + a, s + b) * 2.0
    for a, b in SMALL:
        sc += sim(s + a, s + b)
    best.append((sc, s))
best.sort(reverse=True)
print('top candidate hiragana starts:')
for sc, s in best[:12]:
    print('  start=%d score=%.2f (row %d col %d)' % (s, sc, s // 64, s % 64))
