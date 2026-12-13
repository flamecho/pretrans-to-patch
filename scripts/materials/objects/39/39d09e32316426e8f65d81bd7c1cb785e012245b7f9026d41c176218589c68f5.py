raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
W = _ptp_config.value('input_054cd59847')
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
ink = (img >= 128).astype(np.int32)
rowp = ink.sum(axis=1)
colp = ink.sum(axis=0)
print('rows ink every row (label y%8):')
s = ''
for yy in range(0, 140):
    s += '%d:%d ' % (yy, rowp[yy])
print(s)
rp = rowp - rowp.mean()
ac = np.correlate(rp, rp, 'full')[len(rp) - 1:]
print('row autocorr lag1-32:', [int(ac[l]) for l in range(1, 33)])
cp = colp - colp.mean()
acc = np.correlate(cp, cp, 'full')[len(cp) - 1:]
print('col autocorr lag1-24:', [int(acc[l]) for l in range(1, 25)])
print('blank rows (first 120):', [yy for yy in range(120) if rowp[yy] == 0])
print('total blank rows:', int((rowp == 0).sum()))
