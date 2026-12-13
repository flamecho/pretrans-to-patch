raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, struct, numpy as np
from collections import Counter
W = _ptp_config.value('input_3f40027a84')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
cnt = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cnt[c] += 1
print('distinct', len(cnt), 'total', sum(cnt.values()))
leads = Counter((int(c[:2], 16) for c in cnt))
print('lead bytes:', sorted(leads.items()))

def cint(c):
    return int(c, 16)
vals = sorted((cint(c) for c in cnt))
print('min', hex(vals[0]), 'max', hex(vals[-1]), 'count', len(vals))

def idx(c):
    v = int(c, 16)
    return ((v >> 8) - 129) * 256 + (v & 255)
idxs = sorted((idx(c) for c in cnt))
print('idx min', idxs[0], 'max', idxs[-1])
gaps = [idxs[i + 1] - idxs[i] for i in range(len(idxs) - 1)]
print('idx gaps>1 count', sum((1 for g in gaps if g > 1)), 'max gap', max(gaps))
print('first 30 idx', idxssorted if False else idxs[:30])
top = [(c, cnt[c], idx(c)) for c, _ in cnt.most_common(20)]
print('top codes (code,count,idx_lin):', top)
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
idxarr = np.arange(Wd * Hd)
y = idxarr // Wd
x = idxarr % Wd
blk = y // 8 * (Wd // 32) * 32 * 8 // 32 + 0
rowblocks = Wd // 32
bb = 32 * 8
off2 = (y // 8 * rowblocks + x // 32) * bb + y % 8 * 32 + x % 32
img = px[off2].reshape(Hd, Wd)
ink = (img >= 128).astype(np.int32)
cell = np.zeros((109, 64), dtype=np.int32)
for r in range(109):
    for cc in range(64):
        cell[r, cc] = ink[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8].sum()
flat = cell.reshape(-1)
print('cell ink: min', flat.min(), 'max', flat.max(), 'blank cells', int((flat == 0).sum()))
print('cells 0-48 ink:', [int(v) for v in flat[:48]])
for code, c, ix in top[:12]:
    print('code', code, 'cnt', c, 'linidx', ix, '-> cell ink if linear:', int(flat[ix]) if ix < len(flat) else 'OOB')
