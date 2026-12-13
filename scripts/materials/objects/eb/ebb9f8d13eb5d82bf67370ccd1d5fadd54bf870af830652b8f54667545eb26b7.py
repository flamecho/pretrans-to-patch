raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
img = np.asarray(Image.open(_ptp_config.value('input_408611d1e7')), dtype=np.float32)
H, W = img.shape
ROWS, HGT = (W // 8, 8)
NROWS = H // 8
cells = np.zeros((NROWS * 64, 8, 8), dtype=np.float32)
for r in range(NROWS):
    for c in range(64):
        cells[r * 64 + c] = img[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
cells = np.clip(cells, 0, 255) / 255.0
print('cells:', cells.shape)
cands = []
for b in range(161, 224):
    ch = bytes([b]).decode('cp932')
    cands.append(ch)
for hi in range(129, 159 + 1):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
            cands.append(ch)
        except:
            pass
print('candidates:', len(cands))
f = ImageFont.truetype(_ptp_config.value('input_8685c185dd') if False else _ptp_config.value('input_61957bd870'), 14)
tmats = []
okc = []
for ch in cands:
    im = Image.new('L', (16, 16), 0)
    d = ImageDraw.Draw(im)
    d.text((0, -2), ch, font=f, fill=255)
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = a.reshape(8, 2, 8, 2).mean(axis=(1, 3))
    if a.sum() < 1:
        continue
    tmats.append(a.reshape(-1))
    okc.append(ch)
T = np.stack(tmats)
Tn = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-06)
C = cells.reshape(len(cells), -1)
Cn = C / (np.linalg.norm(C, axis=1, keepdims=True) + 1e-06)
best = np.zeros((len(cells),), dtype=np.float32)
bidx = np.zeros((len(cells),), dtype=np.int32)
for st in range(0, len(cells), 512):
    blk = Cn[st:st + 512] @ Tn.T
    bidx[st:st + 512] = blk.argmax(axis=1)
    best[st:st + 512] = blk.max(axis=1)
print('mean best score:', best.mean())

def slot_char(slot):
    if slot >= len(cells):
        return '?'
    return okc[bidx[slot]]
tests = {'8124': 36, '812e': 46, '8184': 132, '81ae': 174, '825f': 607, '8281': 641, '82df': 735, '820d': 269, '824c': 332}
for h, s in tests.items():
    r, c = divmod(s, 64)
    print(f'code {h} slot {s} (r{r} c{c}): score {best[s]:.2f} char {slot_char(s)!r}')
charset = [okc[bidx[i]] for i in range(len(cells))]
json.dump(charset, open(_ptp_config.value('input_7ae175b396'), 'w', encoding='utf-8'), ensure_ascii=False)
