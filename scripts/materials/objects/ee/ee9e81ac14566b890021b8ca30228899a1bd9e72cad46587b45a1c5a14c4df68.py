raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_d81752c9af')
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
idx = np.arange(Wd * Hd)
y = idx // Wd
x = idx % Wd
rowblocks = Wd // 32
bb = 32 * 8
off2 = (y // 8 * rowblocks + x // 32) * bb + y % 8 * 32 + x % 32
img = (px[off2].reshape(Hd, Wd) >= 96).astype(np.float32)
N = 64 * 109
C = np.zeros((N, 49), dtype=np.float32)
for i in range(N):
    r, c = (i // 64, i % 64)
    C[i] = img[r * 8:r * 8 + 7, c * 8:c * 8 + 7].reshape(-1)
Cn = C - C.mean(axis=1, keepdims=True)
nrm = np.linalg.norm(Cn, axis=1)
nrm[nrm < 1e-06] = 1
Cn = Cn / nrm[:, None]

def sim(i, j):
    return float(Cn[i] @ Cn[j])
small_pairs = [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9)]
dak_pairs = [(10, 11), (12, 13), (14, 15), (16, 17), (18, 19), (20, 21), (22, 23), (24, 25), (26, 27), (28, 29), (30, 31), (45, 46), (47, 48), (49, 50), (51, 52), (53, 54)]
best = []
for s in range(0, N - 84):
    sc = 0.0
    for a, b in small_pairs:
        sc += sim(s + a, s + b)
    for a, b in dak_pairs:
        sc += sim(s + a, s + b)
    for a, b in [(35, 36), (65, 66), (67, 68), (69, 70)]:
        sc += sim(s + a, s + b)
    best.append((sc, s))
best.sort(reverse=True)
print('top candidate hiragana starts:')
for sc, s in best[:10]:
    print('start=%d score=%.2f row=%d col=%d' % (s, sc, s // 64, s % 64))
