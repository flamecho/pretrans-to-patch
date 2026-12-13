raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_52f6febedf')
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
img = px[off2].reshape(Hd, Wd)
ink = img >= 96

def g(i):
    r, c = (i // 64, i % 64)
    return ink[r * 8:r * 8 + 7, c * 8:c * 8 + 7]
N = 64 * 109
res = []
for i in range(N - 1):
    a = g(i)
    b = g(i + 1)
    diff = a ^ b
    n = int(diff.sum())
    if 1 <= n <= 6:
        ys, xs = np.where(diff)
        if ys.min() >= 1 and ys.max() <= 2 and (xs.min() >= 3):
            res.append((i, n))
print('candidate dakuten pairs (i,i+1):', len(res))
for i, n in res[:80]:
    print(i, n)
