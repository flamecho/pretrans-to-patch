raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_b20cf084f2')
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

def cell(r, c, thr=96):
    return img[r * 8:r * 8 + 8, c * 8:c * 8 + 8] >= thr

def art(r, c):
    m = cell(r, c)
    s = ''
    for yy in range(8):
        s += ''.join(('#' if m[yy, xx] else '.' for xx in range(8))) + '\n'
    return s

def art_i(i):
    return art(i // 64, i % 64)
import sys
for i in [130, 131, 132, 133, 134, 136, 138]:
    print('=== idx %d (row %d col %d) ===' % (i, i // 64, i % 64))
    print(art_i(i))
