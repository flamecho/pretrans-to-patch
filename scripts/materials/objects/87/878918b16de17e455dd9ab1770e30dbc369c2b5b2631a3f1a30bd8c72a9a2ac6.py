"""打印若干 cell 的 ASCII 点阵。用法: python art.py cell0 cell1 ... 或 python art.py r:r0-r1 c:c0-c1"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
W = _ptp_config.value('input_b38ecb17a3')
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
IDX = px[o2].reshape(Hd, Wd)
CH = ' .:-=+*#%@'
for arg in sys.argv[1:]:
    if arg.startswith('c'):
        c = int(arg[1:])
        r, cc = (c // 64, c % 64)
        g = IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8]
        print('cell %d (r%dc%d) gi=%d' % (c, r, cc, c - 132))
        for yy in range(8):
            print('  ' + ''.join((CH[min(9, int(v) * 10 // 16)] for v in g[yy])))
        print()
