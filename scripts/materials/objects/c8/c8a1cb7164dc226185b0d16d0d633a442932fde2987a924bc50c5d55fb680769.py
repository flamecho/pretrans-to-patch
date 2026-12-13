raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
d = open(_ptp_config.value('input_091effe13d'), 'rb').read()
px = d[128:446592]
N = len(px)
f = ImageFont.truetype(_ptp_config.value('input_2f141724ab'), 14)
cands = []
for b in range(161, 224):
    try:
        cands.append(bytes([b]).decode('cp932'))
    except:
        pass
for hi in range(129, 160):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            cands.append(bytes([hi, lo]).decode('cp932'))
        except:
            pass
kana = [ch for ch in cands if any((12352 <= ord(c) <= 12543 for c in ch))]
print('kana candidates:', len(kana))

def render(ch, size):
    im = Image.new('L', (size, size), 0)
    ImageDraw.Draw(im).text((0, 0), ch, font=f, fill=255)
    a = np.asarray(im, dtype=np.float32) / 255.0
    return a
t7 = []
t15 = []
for ch in kana:
    a = render(ch, 16)
    b = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((7, 7), Image.BILINEAR), dtype=np.float32) / 255.0
    t7.append(b.reshape(-1))
    c = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((15, 15), Image.BILINEAR), dtype=np.float32) / 255.0
    t15.append(c.reshape(-1))
T7 = np.stack(t7)
T7n = T7 / (np.linalg.norm(T7, axis=1, keepdims=True) + 1e-06)
T15 = np.stack(t15)
T15n = T15 / (np.linalg.norm(T15, axis=1, keepdims=True) + 1e-06)

def unsw(data, Wt, bytes_per_row, layout):
    return data

def geometry_variants():
    yield ('8bpp_512_none', None)

def v_8bpp_512():
    out = np.zeros((872, 512), dtype=np.uint8)
    for y in range(872):
        for x in range(512):
            out[y, x] = px[(y // 8 * 32 + x // 32) * 256 + y % 8 * 32 + x % 32]
    return out

def v_8bpp_512_b16():
    out = np.zeros((872, 512), dtype=np.uint8)
    RB = 512 // 16
    for y in range(872):
        for x in range(512):
            off = (y // 8 * RB + x // 16) * 128 + y % 8 * 16 + x % 16
            if off < N:
                out[y, x] = px[off]
    return out

def v_4bpp_1024_hi():
    WT, HT = (1024, 872)
    out = np.zeros((HT, WT), dtype=np.uint8)
    RB = WT // 16
    for y in range(HT):
        for x in range(WT):
            off = (y // 8 * RB + x // 16) * 64 + y % 8 * 8 + x % 16 // 2
            if off < N:
                b = px[off]
                out[y, x] = b >> 4 if x % 16 % 2 == 0 else b & 15
    return out

def v_4bpp_1024_lo():
    WT, HT = (1024, 872)
    out = np.zeros((HT, WT), dtype=np.uint8)
    RB = WT // 16
    for y in range(HT):
        for x in range(WT):
            off = (y // 8 * RB + x // 16) * 64 + y % 8 * 8 + x % 16 // 2
            if off < N:
                b = px[off]
                out[y, x] = b & 15 if x % 16 % 2 == 0 else b >> 4
    return out

def score_cells(cells, Tn, k=7):
    C = cells.reshape(len(cells), -1).astype(np.float32)
    Cn = C / (np.linalg.norm(C, axis=1, keepdims=True) + 1e-06)
    best = np.zeros(len(cells), dtype=np.float32)
    for st in range(0, len(cells), 1024):
        s = Cn[st:st + 1024] @ Tn.T
        best[st:st + 1024] = s.max(axis=1)
    return best
import sys
for name, fn, pitch, h in [('A8bpp512b32', v_8bpp_512, 8, 8), ('B8bpp512b16', v_8bpp_512_b16, 8, 8)]:
    img = fn()
    a = np.asarray(img, dtype=np.float32) / 255.0
    Hh, Ww = a.shape
    cells = np.zeros((Hh // h * (Ww // pitch), h, pitch), dtype=np.float32)
    for r in range(Hh // h):
        for c in range(Ww // pitch):
            cells[r * (Ww // pitch) + c] = a[r * h:(r + 1) * h, c * pitch:(c + 1) * pitch]
    if pitch == 8:
        s = score_cells(cells, T7n)
    else:
        s = score_cells(cells, T15n)
    good = (s > 0.75).sum()
    print(f'{name}: cells={len(cells)} mean={s.mean():.3f} good(>0.75)={good}')
np.save(_ptp_config.value('input_c3b8b175bc'), np.asarray(v_8bpp_512(), dtype=np.uint8))
print('saved variant A for reuse')
