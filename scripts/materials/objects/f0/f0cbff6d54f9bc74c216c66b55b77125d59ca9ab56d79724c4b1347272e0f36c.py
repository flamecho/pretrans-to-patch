raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def render(path, out_prefix, limit=9):
    b = open(path, 'rb').read()
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
    pal = None
    if p8c:
        pal_off = dataOffset + dataSize - 1024 * p8c
        pal = np.frombuffer(b[pal_off:pal_off + 1024 * p8c], dtype=np.uint8).reshape(-1, 4)
    print(path.split('/')[-1], 'tex', texCount, 'p8', p8c)
    for t in range(min(texCount, limit)):
        row = b[32 + 32 * t:32 + 32 * t + 32]
        eo, eds = struct.unpack_from('<ii', row, 0)
        u16 = struct.unpack_from('<4H', row, 24)
        h, w = (u16[0], u16[1])
        fmt = struct.unpack_from('<H', row, 22)[0]
        hp = (h + 7) // 8 * 8
        if w * hp != eds:
            print(f'  tex{t}: fmt={fmt:#x} {w}x{h} pad {hp} -> {w * hp} != {eds}')
            continue
        px = b[dataOffset + eo:dataOffset + eo + eds]
        arr = np.frombuffer(px, dtype=np.uint8).reshape(hp, w)
        out = np.zeros((hp, w), dtype=np.uint8)
        RB = w // 16
        if w % 16 == 0:
            for y in range(hp):
                for x in range(w):
                    out[y, x] = arr[(y // 8 * RB + x // 16) * 128 + y % 8 * 16 + x % 16]
        else:
            out = arr
        img = Image.frombytes('L', (w, hp), out.tobytes())
        img.save(f'{out_prefix}{t}_gray.png')
        if pal is not None:
            rgba = pal[out]
            img2 = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
            bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
            bg.alpha_composite(img2)
            bg.save(f'{out_prefix}{t}.png')
        print(f'  tex{t}: fmt={fmt:#x} {w}x{h} saved')
render(_ptp_config.value('input_cf661e8afd'), _ptp_config.value('input_b3dfbd7c6a'))
render(_ptp_config.value('input_8846a9bccb'), _ptp_config.value('input_0198f3bc6b'))
