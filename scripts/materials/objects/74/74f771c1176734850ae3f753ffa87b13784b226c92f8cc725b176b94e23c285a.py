"""多格并排 ASCII 点阵。用法: python art3.py c0 c1 [per]   (默认 8 格一行)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
W = _ptp_config.value('input_2270ca112e')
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
c0 = int(sys.argv[1])
c1 = int(sys.argv[2])
per = int(sys.argv[3]) if len(sys.argv) > 3 else 8
for start in range(c0, c1 + 1, per):
    group = list(range(start, min(start + per, c1 + 1)))
    hdr = ''
    for c in group:
        hdr += ('c%-3d' % c).ljust(10)
    print(hdr)
    for yy in range(8):
        line = ''
        for c in group:
            r, cc = (c // 64, c % 64)
            g = IDX[r * 8 + yy, cc * 8:cc * 8 + 8]
            line += ''.join(('#' if v >= 6 else '+' if v >= 2 else '.' for v in g)) + '  '
        print(line)
    print()
