raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
d = open(_ptp_config.value('input_c8460bcada'), 'rb').read()
px = d[128:446592]
N = len(px)

def build(bw, bh, W):
    H = N // W
    out = np.zeros((H, W), dtype=np.uint8)
    rowblocks = W // bw
    blkbytes = bw * bh
    for y in range(H):
        for x in range(W):
            blk = y // bh * rowblocks + x // bw
            off = blk * blkbytes + y % bh * bw + x % bw
            if off < N:
                out[y, x] = px[off]
    return out
for bw, bh, W in [(32, 8, 512), (64, 8, 512), (32, 4, 512), (16, 8, 1024)]:
    img = build(bw, bh, W)
    H = N // W
    Image.frombytes('L', (W, H), img.tobytes()).save(f"{_ptp_config.value('input_50a33f5fb0')}{bw}x{bh}_w{W}.png")
    Image.frombytes('L', (W, H), img.tobytes()).crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(f"{_ptp_config.value('input_50a33f5fb0')}{bw}x{bh}_w{W}_z.png")
    print('saved', bw, bh, W)
