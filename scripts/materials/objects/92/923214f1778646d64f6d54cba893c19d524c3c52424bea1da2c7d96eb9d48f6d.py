raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_11f58ce78a'), 'rb').read()
px = d[128:446592]
W = 512
H = 446464 // W

def unswizzle88(data, w, h):
    out = bytearray(w * h)
    rowblocks = w // 8
    for y in range(h):
        for x in range(w):
            i = y // 8 * rowblocks * 64 + x // 8 * 64 + y % 8 * 8 + x % 8
            if i < len(data):
                out[y * w + x] = data[i]
    return bytes(out)
for start, name in [(128, 's80'), (192, 'sc0')]:
    p = d[start:446592]
    H = len(p) // W
    lin = np.frombuffer(unswizzle88(p, W, H), dtype=np.uint8).reshape(H, W)
    img = Image.frombytes('L', (W, H), lin.tobytes())
    img.save(f"{_ptp_config.value('input_ecd3b94af4')}{name}.png")
    img.crop((0, 0, 128, 32)).resize((1024, 256), Image.NEAREST).save(f"{_ptp_config.value('input_0e2b9da49f')}{name}.png")
    print(name, img.size)
