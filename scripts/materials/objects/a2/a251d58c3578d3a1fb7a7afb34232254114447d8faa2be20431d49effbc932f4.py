raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
d = open(_ptp_config.value('input_aef9d0da8f'), 'rb').read()
px = d[128:446592]
N = len(px)
W, H = (512, 872)
out = np.zeros((H, W), dtype=np.uint8)
RB = W // 16
for y in range(H):
    for x in range(W):
        off = (y // 8 * RB + x // 16) * 128 + y % 8 * 16 + x % 16
        out[y, x] = px[off]
img = Image.frombytes('L', (W, H), out.tobytes())
img.save(_ptp_config.value('input_8a8d0243fe'))
f = ImageFont.truetype(_ptp_config.value('input_0890d50262'), 14)
kana = []
for hi in range(129, 160):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
            if any((12352 <= ord(c) <= 12543 for c in ch)):
                kana.append(ch)
        except:
            pass
t7 = []
for ch in kana:
    im = Image.new('L', (16, 16), 0)
    ImageDraw.Draw(im).text((0, -2), ch, font=f, fill=255)
    a = np.asarray(im, dtype=np.float32) / 255.0
    b = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((8, 8), Image.BILINEAR), dtype=np.float32) / 255.0
    t7.append(b.reshape(-1))
T = np.stack(t7)
Tn = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-06)
a = out.astype(np.float32) / 255.0
cells = np.zeros((H // 8 * (W // 8), 8, 8), dtype=np.float32)
for r in range(H // 8):
    for c in range(W // 8):
        cells[r * (W // 8) + c] = a[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
C = cells.reshape(len(cells), -1)
Cn = C / (np.linalg.norm(C, axis=1, keepdims=True) + 1e-06)
best = np.zeros(len(cells), dtype=np.float32)
bidx = np.zeros(len(cells), dtype=np.int32)
for st in range(0, len(cells), 1024):
    s = Cn[st:st + 1024] @ Tn.T
    bidx[st:st + 1024] = s.argmax(axis=1)
    best[st:st + 1024] = s.max(axis=1)
print('mean kana-match:', best.mean().round(3))
good = best > 0.8
runs = []
s = None
for i, g in enumerate(good):
    if g and s is None:
        s = i
    if not g and s is not None:
        runs.append((s, i - s))
        s = None
if s is not None:
    runs.append((s, len(good) - s))
runs.sort(key=lambda x: -x[1])
print('top good-runs:', runs[:8])
np.save(_ptp_config.value('input_1f7b83181c'), out)
