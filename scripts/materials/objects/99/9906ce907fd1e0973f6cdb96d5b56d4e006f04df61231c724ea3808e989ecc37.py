raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_5a2b0fa2a5')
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

def cellmask(r, c, thr=96):
    return img[r * 8:r * 8 + 8, c * 8:c * 8 + 8] >= thr

def strip(rstart, rnum, cstart, cnum):
    """print cells in a grid, nnum cells per visual row-block of 8"""
    for r in range(rstart, rstart + rnum):
        masks = [cellmask(r, c) for c in range(cstart, cstart + cnum)]
        for yy in range(8):
            line = ''
            for m in masks:
                line += ''.join(('#' if m[yy, xx] else '.' for xx in range(8))) + ' '
            print(line)
        labels = ' '.join(('%-8d' % (r * 64 + c) for c in range(cstart, cstart + cnum)))
        print(labels)
        print()
import sys
rstart = int(sys.argv[1])
rnum = int(sys.argv[2])
cstart = int(sys.argv[3])
cnum = int(sys.argv[4])
strip(rstart, rnum, cstart, cnum)
