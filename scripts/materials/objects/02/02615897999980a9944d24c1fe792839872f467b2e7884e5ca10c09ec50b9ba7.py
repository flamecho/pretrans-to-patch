raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def unswizzle(data, w, h):
    out = bytearray(w * h)
    rowblocks = max(1, w // 16)
    for y in range(h):
        for x in range(w):
            i = y // 8 * rowblocks * 128 + x // 16 * 128 + y % 8 * 16 + x % 16
            out[y * w + x] = data[i] if i < len(data) else 0
    return out
b = open(_ptp_config.value('input_ed69dd170b'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
for t in range(texCount):
    row = b[32 + 32 * t:32 + 32 * t + 32]
    eo, eds = struct.unpack_from('<ii', row, 0)
    w = struct.unpack_from('<h', row, 26)[0]
    h = struct.unpack_from('<h', row, 24)[0]
    hp = (h + 7) // 8 * 8
    if w * hp != eds:
        print(f'tex{t}: w{w} h{h} padded {hp} -> {w * hp} != {eds}, skip')
        continue
    px = b[dataOffset + eo:dataOffset + eo + eds]
    lin = unswizzle(px, w, hp)
    rgba = pal[lin]
    img = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
    bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
    bg.alpha_composite(img)
    bg.resize((w * 2, hp * 2), Image.NEAREST).save(f"{_ptp_config.value('input_24b9d90740')}{t}.png")
    print(f'tex{t}: saved {w}x{hp}')
