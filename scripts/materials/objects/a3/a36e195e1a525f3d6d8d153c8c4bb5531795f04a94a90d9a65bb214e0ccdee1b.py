raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json, glob, collections
from PIL import Image, ImageFont, ImageDraw
a = np.asarray(Image.open(_ptp_config.value('input_e6d60f3a53')))
H, W = a.shape
CW, CH = (8, 16)
COLS = W // CW
ROWS = 54
cells = []
for r in range(ROWS):
    for c in range(COLS):
        g = a[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW].astype(np.float32) * 17.0
        cells.append(g)
cells = np.stack(cells)
flat = cells.reshape(len(cells), -1)
fnorm = flat / (np.linalg.norm(flat, axis=1, keepdims=True) + 1e-06)
cands = []
for cp in list(range(12288, 12544)) + list(range(12353, 12544)) + list(range(19968, 40880)) + list(range(65280, 65392)) + list(range(913, 970)) + list(range(9312, 9332)) + [32]:
    cands.append(chr(cp))
fonts = [_ptp_config.value('input_810fe70f4c'), _ptp_config.value('input_956854ae66'), _ptp_config.value('input_a244e09b69')]
bestmap = None
bestscore = -1
for fp in fonts:
    for size in [12, 13, 14, 15, 16]:
        try:
            f = ImageFont.truetype(fp, size)
        except:
            continue
        vecs = []
        ok = []
        for i, ch in enumerate(cands):
            img = Image.new('L', (32, 16), 0)
            ImageDraw.Draw(img).text((2, -2), ch, font=f, fill=255)
            arr = np.asarray(img, dtype=np.float32)
            s = arr.reshape(16, 16, 2).mean(axis=2)
            s = arr[:, :16].reshape(16, 8, 2).mean(axis=2) if False else None
            img2 = Image.new('L', (16, 16), 0)
            ImageDraw.Draw(img2).text((0, -2), ch, font=f, fill=255)
            a2 = np.asarray(img2, dtype=np.float32)
            sq = a2.reshape(16, 8, 2).mean(axis=2)
            b = sq.reshape(-1)
            if (b > 40).sum() < 2:
                continue
            vecs.append(b)
            ok.append(i)
        V = np.stack(vecs)
        Vn = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-06)
        S = fnorm @ Vn.T
        bi = S.argmax(axis=1)
        bs = S.max(axis=1)
        sc = bs.mean()
        if sc > bestscore:
            bestscore = sc
            bestmap = [cands[ok[j]] for j in bi]
            bestbs = bs
            bestcfg = (fp, size)
print('best cfg', bestcfg, 'mean', round(bestscore, 3))
json.dump([{'cell': i, 'char': bestmap[i], 's': float(bestbs[i])} for i in range(len(bestmap))], open(_ptp_config.value('input_6e8caa73a8'), 'w'), ensure_ascii=False)
np.save(_ptp_config.value('input_09761bfdf5'), cells)
inksum = (cells > 60).sum(axis=(1, 2))
blanks = [i for i in range(len(cells)) if inksum[i] < 3]
print('near-blank cells:', blanks[:20])
runs = json.load(open(_ptp_config.value('input_04c998173e')))
freq = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if b[i] == 10:
            continue
        freq[b[i:i + 2]] += 1
real = {c: n for c, n in freq.items() if n >= 50}
codes = sorted(real)
dec = {c: bestmap[i] if i < len(bestmap) else '?' for i, c in enumerate(codes)}
print('rank of 8124:', codes.index(b'\x81$'), '->', dec.get(b'\x81$'))
print('rank of 812e:', codes.index(b'\x81.'), '->', dec.get(b'\x81.'))
print('rank of 8184:', codes.index(b'\x81\x84'), '->', dec.get(b'\x81\x84'))
d = open(_ptp_config.value('input_8b81e764b4'), 'rb').read()

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 239
res = []
i = 0
while i < len(d) - 1:
    if is_lead(d[i]):
        j = i
        buf = bytearray()
        while j + 1 < len(d):
            if is_lead(d[j]):
                buf += d[j:j + 2]
                j += 2
            elif d[j] == 10 and j + 1 < len(d) and is_lead(d[j + 1]):
                buf.append(10)
                j += 1
            else:
                break
        if len(buf) >= 20:
            res.append(bytes(buf))
        i = j
    else:
        i += 1
for r in res[:15]:
    out = []
    k = 0
    while k < len(r) - 1:
        if r[k] == 10:
            out.append('⏎')
            k += 1
            continue
        out.append(dec.get(r[k:k + 2], '·'))
        k += 2
    print(' ', ''.join(out))
