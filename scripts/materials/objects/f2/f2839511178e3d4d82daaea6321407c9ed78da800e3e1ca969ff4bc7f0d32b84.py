raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
d = open(_ptp_config.value('input_d3c6c63a1a'), 'rb').read()
px = d[128:446592]
N = len(px)

def try_variant(bw, bh, layout, W):
    H = N // W
    if H < 8:
        return None
    out = np.zeros((H, W), dtype=np.uint8)
    rowblocks = W // bw
    maxblk = N // (bw * bh)
    for y in range(H):
        for x in range(W):
            blk = y // bh * rowblocks + x // bw
            if blk >= maxblk:
                continue
            if layout == 'row':
                off = blk * bw * bh + y % bh * bw + x % bw
            else:
                off = blk * bw * bh + x % bw * bh + y % bh
            out[y, x] = px[off]
    return out

def score(img):
    a = img.astype(np.float32) / 255.0
    H, W = a.shape
    reg = a[16:min(H, 420), :]
    col = reg.sum(axis=0)
    col = col / (col.max() + 1e-06)
    best = 0
    for ph in range(16):
        gut = [(col[(ph + 16 * i - 1) % W] + col[(ph + 16 * i) % W]) / 2 for i in range(W // 16)]
        best = max(best, 1 - np.mean(gut))
    return best
results = []
for bw, bh in [(16, 8), (32, 8), (8, 8), (16, 4), (32, 4), (64, 8), (8, 4)]:
    for layout in ['row', 'col']:
        for W in [256, 512, 1024]:
            img = try_variant(bw, bh, layout, W)
            if img is None:
                continue
            s = score(img)
            results.append((s, bw, bh, layout, W))
results.sort(reverse=True)
for s, bw, bh, layout, W in results[:10]:
    print(f'score {s:.3f}  block {bw}x{bh} layout={layout} W={W}')
s, bw, bh, layout, W = results[0]
img = try_variant(bw, bh, layout, W)
H = N // W
Image.frombytes('L', (W, H), img.tobytes()).save(_ptp_config.value('input_0acbe76365'))
Image.frombytes('L', (W, H), img.tobytes()).crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_323a5d9f2b'))
print('saved best')
