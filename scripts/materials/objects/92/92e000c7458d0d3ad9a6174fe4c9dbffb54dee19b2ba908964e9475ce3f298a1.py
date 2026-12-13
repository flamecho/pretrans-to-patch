"""Match every atlas glyph (CDAR 2706) against a rendered JP font to build gi->char."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, json
import numpy as np
from PIL import Image, ImageFont, ImageDraw
sys.path.insert(0, _ptp_config.value('input_dbdd22996a'))
from font import glyph_img, PER_PAGE
CELL = 28
N = 116 * PER_PAGE
cands = []
for b in range(161, 224):
    cands.append(bytes([b]).decode('cp932'))
for o in range(32, 127):
    cands.append(chr(o))
seen = set(cands)
for hi in range(129, 253):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1 or ch in seen:
            continue
        seen.add(ch)
        cands.append(ch)
print('candidates:', len(cands))
FONTS = [_ptp_config.value('input_0bf43ead26'), _ptp_config.value('input_3941812ac0'), _ptp_config.value('input_41efc0fe61')]

def render(ch, font, size=28, dx=0, dy=0):
    im = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(im)
    d.text((dx, dy), ch, font=font, fill=255)
    return np.asarray(im, np.float32) / 255.0

def norm2(a):
    v = a.reshape(-1)
    return (v, np.linalg.norm(v) + 1e-06)
A = np.zeros((N, CELL * CELL), np.float32)
for gi in range(N):
    g = glyph_img(gi).astype(np.float32) / 255.0
    A[gi] = g.reshape(-1)
An = A / (np.linalg.norm(A, axis=1, keepdims=True) + 1e-06)
occ = np.linalg.norm(A, axis=1) > 1.0
for fpath in FONTS:
    f = ImageFont.truetype(fpath, 26)
    Ts = []
    okc = []
    for ch in cands:
        a = render(ch, f)
        if a.sum() < 0.5:
            continue
        Ts.append(a.reshape(-1))
        okc.append(ch)
    T = np.stack(Ts)
    Tn = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-06)
    best = np.zeros(N, np.float32)
    bidx = np.zeros(N, np.int32)
    for st in range(0, N, 256):
        blk = An[st:st + 256] @ Tn.T
        bidx[st:st + 256] = blk.argmax(1)
        best[st:st + 256] = blk.max(1)
    print('=== font', fpath, 'mean best(nonempty)=%.3f' % best[occ].mean())
    for gi in [0, 9, 10, 23, 26, 64, 66, 83, 91, 96, 207, 208, 217]:
        print('  gi=%d -> %r  score=%.3f' % (gi, okc[bidx[gi]], best[gi]))
