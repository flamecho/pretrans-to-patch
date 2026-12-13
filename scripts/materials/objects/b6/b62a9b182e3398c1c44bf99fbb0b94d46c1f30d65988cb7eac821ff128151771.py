raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def unswizzle(data, w, h):
    out = bytearray(w * h)
    rowblocks = w // 16
    for y in range(h):
        for x in range(w):
            out[y * w + x] = data[y // 8 * rowblocks * 128 + x // 16 * 128 + y % 8 * 16 + x % 16]
    return out
b = open(_ptp_config.value('input_8076f21414'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
print('texCount', texCount, 'dataOff', hex(dataOffset), 'dataSize', hex(dataSize), 'p8', p8c)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
for t in range(texCount):
    row = b[32 + 32 * t:32 + 32 * t + 32]
    eo, eds = struct.unpack_from('<ii', row, 0)
    w = struct.unpack_from('<h', row, 26)[0]
    h = struct.unpack_from('<h', row, 24)[0]
    print(f'tex{t}: eo={eo:#x} eds={eds} try w={w} h={h}')
for t in range(texCount):
    row = b[32 + 32 * t:32 + 32 * t + 32]
    eo, eds = struct.unpack_from('<ii', row, 0)
    cands = [(w, hh) for w in (256, 512, 1024) for hh in (64, 128, 256, 512) if w * hh == eds]
    print(f'tex{t}: eo={eo:#x} eds={eds} cands={cands}')
    if not cands:
        continue
    w, hh = cands[0]
    px = b[dataOffset + eo:dataOffset + eo + eds]
    lin = unswizzle(px, w, hh)
    rgba = pal[lin]
    img = Image.frombytes('RGBA', (w, hh), rgba.tobytes())
    bg = Image.new('RGBA', (w, hh), (255, 255, 255, 255))
    bg.alpha_composite(img)
    bg.save(f"{_ptp_config.value('input_a41452c7e0')}{t}.png")
    print('  saved', f'omsg{t}.png', w, hh)
