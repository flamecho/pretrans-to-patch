raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
a = np.asarray(Image.open(_ptp_config.value('input_0bd2bb3137')), dtype=np.float32)
H, W = a.shape
cells = []
for r in range(54):
    y0 = 8 + 16 * r
    if y0 + 16 > H:
        break
    for c in range(64):
        g = a[y0:y0 + 16, c * 8:c * 8 + 8]
        cells.append(g)
cells = np.stack(cells)
print('cells', cells.shape)
flat = cells.reshape(len(cells), -1)
fn = flat / (np.linalg.norm(flat, axis=1, keepdims=True) + 1e-06)
cands = [chr(32)]
for cp in list(range(12288, 12544)) + list(range(12353, 12544)) + list(range(19968, 40880)) + list(range(65281, 65392)) + list(range(913, 970)) + list(range(9312, 9332)):
    cands.append(chr(cp))
print('cands', len(cands))
best = None
for fp in [_ptp_config.value('input_6357791830'), _ptp_config.value('input_adc5fa5c7d')]:
    for size in [13, 14, 15, 16]:
        try:
            f = ImageFont.truetype(fp, size)
        except:
            continue
        for dy in [-3, -2, -1, 0]:
            vecs = []
            ok = []
            for i, ch in enumerate(cands):
                img = Image.new('L', (16, 18), 0)
                ImageDraw.Draw(img).text((1, 8 + dy), ch, font=f, fill=255)
                arr = np.asarray(img, dtype=np.float32)[:16]
                sq = arr.reshape(16, 8, 2).mean(axis=2).reshape(-1)
                if (sq > 60).sum() < 2:
                    continue
                vecs.append(sq)
                ok.append(i)
            V = np.stack(vecs)
            Vn = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-06)
            S = fn @ Vn.T
            bi = S.argmax(axis=1)
            bs = S.max(axis=1)
            sc = bs.mean()
            if best is None or sc > best[0]:
                best = (sc, [cands[ok[j]] for j in bi], bs, (fp, size, dy))
            print(fp.split('/')[-1], size, dy, round(sc, 4))
sc, mapped, bs, cfg = best
print('BEST', cfg, round(sc, 4))
json.dump([{'cell': i, 'char': mapped[i], 's': float(bs[i])} for i in range(len(mapped))], open(_ptp_config.value('input_2a5bb2f54d'), 'w'), ensure_ascii=False)
for i in range(40):
    print(f'{i:4d}: {mapped[i]} ({bs[i]:.2f})')
