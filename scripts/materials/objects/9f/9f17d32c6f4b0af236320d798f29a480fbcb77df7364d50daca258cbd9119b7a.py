raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
d = open(_ptp_config.value('input_2ad7bb8ba8'), 'rb').read()
e0 = d[64:446592]
px = e0[64:]
W, H = (512, 872)

def unswizzle(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            out[y * w + x] = data[(y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return bytes(out)
lin = np.frombuffer(unswizzle(px, W, H), dtype=np.uint8).reshape(H, W)
CELL = 16
COLS = 32
ROWS = 54
cells = []
for r in range(ROWS):
    for c in range(COLS):
        cells.append(lin[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL].copy())
cells = np.stack(cells).astype(np.float32)
print('cells', cells.shape)
ink = (cells >= 3).astype(np.float32)
cellvec = ink.reshape(len(cells), -1)
cands = []
for cp in range(32, 65536):
    ch = chr(cp)
    o = ord(ch)
    if 12353 <= o <= 12543 or 19968 <= o <= 40879 or 12288 <= o <= 12351 or (65280 <= o <= 65519) or (913 <= o <= 969) or (9312 <= o <= 9331) or (12448 <= o <= 12543):
        cands.append(ch)
fonts = [_ptp_config.value('input_cc307d7efe'), _ptp_config.value('input_baa388f093'), _ptp_config.value('input_884d3d8ec3')]
print('cands', len(cands))
best = None
import itertools
for fpath in fonts:
    try:
        f = ImageFont.truetype(fpath, 14)
    except Exception as e:
        print('font fail', fpath, e)
        continue
    vecs = []
    ok_idx = []
    for i, ch in enumerate(cands):
        img = Image.new('L', (16, 16), 0)
        dr = ImageDraw.Draw(img)
        dr.text((0, -2), ch, font=f, fill=255)
        a = np.asarray(img, dtype=np.float32)
        b = (a > 100).astype(np.float32)
        if b.sum() < 2:
            continue
        vecs.append(b.reshape(-1))
        ok_idx.append(i)
    V = np.stack(vecs)
    Vn = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-06)
    Cn = cellvec / (np.linalg.norm(cellvec, axis=1, keepdims=True) + 1e-06)
    S = Cn @ Vn.T
    bi = S.argmax(axis=1)
    bs = S.max(axis=1)
    sc = bs.mean()
    print(f'font {fpath}: mean best score {sc:.3f}')
    if best is None or sc > best[0]:
        best = (sc, [cands[ok_idx[j]] for j in bi], bs, fpath)
sc, mapped, bs, fpath = best
print('best font', fpath, 'mean', sc)
np.save(_ptp_config.value('input_0c654ce63c'), ink)
json.dump({'font': fpath, 'map': [{'cell': i, 'char': mapped[i], 'score': float(bs[i])} for i in range(len(mapped))]}, open(_ptp_config.value('input_1dbbb6e355'), 'w'), ensure_ascii=False)
for i in range(0, 80):
    print(f'cell {i:4d} ({i // 32},{i % 32}) score {bs[i]:.2f}: {mapped[i]}')
