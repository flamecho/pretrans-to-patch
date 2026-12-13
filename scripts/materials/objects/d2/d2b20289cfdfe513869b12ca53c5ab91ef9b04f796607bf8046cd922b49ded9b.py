raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
from collections import Counter
W = _ptp_config.value('input_075f796a5d')
d = open(W + 'ar999_0000.bin', 'rb').read()
cnt = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(cnt):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
print('e0 len', len(e0), hex(off), hex(end))
pal = e0[:64]
print('palette first16', list(pal[:16]))
px = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8).reshape(-1)
print('px len', len(px))
Wd, Hd = (512, 872)

def unswizzle(px, W, H, bw=32, bh=8):
    out = np.zeros(W * H, dtype=np.uint8)
    rowblocks = W // bw
    bb = bw * bh
    idx = np.arange(W * H)
    y = idx // W
    x = idx % W
    blk = y // bh * rowblocks + x // bw
    off2 = blk * bb + y % bh * bw + x % bw
    out = px[off2]
    return out.reshape(H, W)
img = unswizzle(px, Wd, Hd)
print('img shape', img.shape, 'min', img.min(), 'max', img.max())
u, c = np.unique(img, return_counts=True)
print('unique vals', list(zip(u.tolist(), c.tolist()))[:20])
ink = (img >= 128).astype(np.int32)
colprof = ink.sum(axis=0)
rowprof = ink.sum(axis=1)
print('col ink profile (first 80):', colprof[:80].tolist())
print('cols with zero ink (first 120):', [i for i in range(120) if colprof[i] == 0][:60])
print('row ink profile (first 60):', rowprof[:60].tolist())
g = [int(colprof[x]) for x in range(Wd) if x % 8 == 7]
print('ink at x%8==7: sum', sum(g), 'max', max(g))
g2 = [int(colprof[x]) for x in range(Wd) if x % 8 != 7]
print('ink elsewhere: sum', sum(g2))
