raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_9b7ccc4fa3')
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

def g(k):
    r, c = (k // 64, k % 64)
    return img[r * 8:r * 8 + 7, c * 8:c * 8 + 7]

def is_bar(m):
    rows = m.sum(axis=1)
    nz = [r for r in range(7) if rows[r] > 0]
    if len(nz) != 1:
        return False
    return rows[nz[0]] >= 4
bars = [k for k in range(N) if is_bar(g(k))]
print('horizontal-bar cells:', bars[:40], 'count', len(bars))

def is_dot(m):
    s = int(m.sum())
    if not 2 <= s <= 10:
        return False
    ys, xs = np.where(m)
    return ys.min() >= 3 and xs.max() <= 4
dots = [k for k in range(N) if is_dot(g(k))]
print('small-dot-lowerleft cells:', dots[:60], 'count', len(dots))

def is_mini(m):
    s = int(m.sum())
    if not 1 <= s <= 5:
        return False
    return True
mini = [k for k in range(N) if is_mini(g(k))]
print('mini cells count', len(mini), mini[:60])
