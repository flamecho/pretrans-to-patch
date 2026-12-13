raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
a = np.asarray(Image.open(_ptp_config.value('input_a61f68e13b')))
H, W = a.shape
CW, CH = (8, 16)
COLS = W // CW
ROWS = 54
cells = []
for r in range(ROWS):
    for c in range(COLS):
        g = a[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]
        g16 = np.repeat(g, 2, axis=1)
        cells.append(g16)
cells = np.stack(cells).astype(np.float32)
print('cells', cells.shape)
ink = (cells >= 60).astype(np.float32)
cellvec = ink.reshape(len(cells), -1)
cands = []
for cp in list(range(12288, 12544)) + list(range(12353, 12544)) + list(range(19968, 40880)) + list(range(65280, 65392)) + list(range(913, 970)) + list(range(9312, 9332)):
    cands.append(chr(cp))
f = ImageFont.truetype(_ptp_config.value('input_2efd0c1748'), 14)
vecs = []
ok = []
for i, ch in enumerate(cands):
    img = Image.new('L', (16, 16), 0)
    ImageDraw.Draw(img).text((0, -2), ch, font=f, fill=255)
    b = (np.asarray(img) > 100).astype(np.float32)
    if b.sum() < 2:
        continue
    vecs.append(b.reshape(-1))
    ok.append(i)
V = np.stack(vecs)
Vn = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-06)
Cn = cellvec / (np.linalg.norm(cellvec, axis=1, keepdims=True) + 1e-06)
S = Cn @ Vn.T
bi = S.argmax(axis=1)
bs = S.max(axis=1)
mapped = [cands[ok[j]] for j in bi]
print('mean score', bs.mean().round(3))
np.save(_ptp_config.value('input_b616e6c370'), ink)
json.dump([{'cell': i, 'char': mapped[i], 's': float(bs[i])} for i in range(len(mapped))], open(_ptp_config.value('input_986c0e45d6'), 'w'), ensure_ascii=False)
for i in range(64):
    print(f'cell {i:4d} r{i // COLS} c{i % COLS}  {bs[i]:.2f} {mapped[i]}')
