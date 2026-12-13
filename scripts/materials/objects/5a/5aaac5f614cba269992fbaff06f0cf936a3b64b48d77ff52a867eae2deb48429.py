"""统计游戏文本中用到的全部 2 字节码，映射到图集 cell，并导出字形位图。
输出: need_codes.json / need_glyphs.npy (N,8,8) / 对照大图
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_eed971aa64')
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
cnt = {}
for m in msgs:
    for c in m:
        cnt[c] = cnt.get(c, 0) + 1
print('distinct codes used:', len(cnt))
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
rows = []
for code in sorted(cnt, key=lambda c: (int(c, 16) >> 8, int(c, 16) & 255)):
    v = int(code, 16)
    lead, trail = (v >> 8, v & 255)
    gi = (lead - 129) * 256 + trail if 129 <= lead <= 159 or 224 <= lead <= 252 else None
    cell = gi + 132 if gi is not None else None
    g = None
    if cell is not None and 0 <= cell < 64 * 109:
        r, cc = (cell // 64, cell % 64)
        g = IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8].astype(np.uint8)
    rows.append({'code': code, 'gi': gi, 'cell': cell, 'cnt': cnt[code]})
json.dump(rows, open(W + 'need_codes.json', 'w', encoding='utf-8'), ensure_ascii=False)
gs = np.zeros((len(rows), 8, 8), np.uint8)
for k, r in enumerate(rows):
    if r['cell'] is not None and 0 <= r['cell'] < 64 * 109:
        c = r['cell']
        rw, cc = (c // 64, c % 64)
        gs[k] = IDX[rw * 8:rw * 8 + 8, cc * 8:cc * 8 + 8]
np.save(W + 'need_glyphs.npy', gs)
print('saved need_glyphs.npy', gs.shape)
gis = [r['gi'] for r in rows if r['gi'] is not None]
print('gi range %d..%d ; cells %d..%d' % (min(gis), max(gis), min(gis) + 132, max(gis) + 132))
print('total text codes', sum(cnt.values()))
