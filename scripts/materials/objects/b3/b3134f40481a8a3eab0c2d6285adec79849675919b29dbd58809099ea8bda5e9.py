raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
d = open(_ptp_config.value('input_bab540c2b2'), 'rb').read()
e0 = d[64:446592]
px = e0[64:]
W, H = (512, 872)

def unswizzle(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        by = y // 8 * (w // 16) * 128
        for x in range(w):
            idx = by + y % 8 * 16 + x // 16 * 8 * 16 + x % 16
            out[y * w + x] = data[(y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return bytes(out)
lin = unswizzle(px, W, H)
Image.frombytes('L', (W, H), lin).save(_ptp_config.value('input_8c409f7e5f'))
print('saved unswizzled')
