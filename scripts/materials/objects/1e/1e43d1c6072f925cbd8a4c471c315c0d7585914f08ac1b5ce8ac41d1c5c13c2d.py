raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image
sys.path.insert(0, _ptp_config.value('input_f7ddb45ebb'))

def unswizzle(data, w, h, bpp):
    out = bytearray(w * h * bpp)
    rowblocks = w * bpp // 16
    for y in range(h):
        for x in range(w * bpp):
            blk = y // 8 * rowblocks + x // 16
            out[y * w * bpp + x] = data[blk * 128 + y % 8 * 16 + x % 16]
    return out

def load_gxt(path, dump_png):
    b = open(path, 'rb').read()
    magic = b[:4]
    version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
    print('magic', magic, 'ver', hex(version), 'tex', texCount, 'dataOff', hex(dataOffset), 'dataSize', hex(dataSize))
    off = 32
    for t in range(texCount):
        eo, eds, palidx, flags, typ, fmt = struct.unpack_from('<iiIIii', b, off)
        w, h = struct.unpack_from('<hh', b, off + 24)
        print(f'tex{t}: off={eo:#x} size={eds} type={typ} fmt={fmt:#x} {w}x{h}')
        px = b[dataOffset + eo:dataOffset + eo + eds]
        if fmt in (3, 4, 5):
            bpp = 1
        elif fmt in (6, 7):
            bpp = 0.5
        elif fmt == 14:
            bpp = 1
        else:
            bpp = 1
        if bpp == 1:
            lin = unswizzle(px, w, h, 1)
            img = Image.frombytes('L', (w, h), bytes(lin))
        else:
            lin = unswizzle(px, w // 2, h, 1)
            arr = np.frombuffer(bytes(lin), dtype=np.uint8)
            hi = (arr >> 4).astype(np.uint8)
            lo = (arr & 15).astype(np.uint8)
            inter = np.empty(len(arr) * 2, dtype=np.uint8)
            inter[0::2] = hi
            inter[1::2] = lo
            img = Image.frombytes('L', (w, h), inter.tobytes())
        img.save(dump_png + f'.t{t}.png')
        print('  saved', dump_png + f'.t{t}.png')
        off += 32
load_gxt(_ptp_config.value('input_86124e07ae'), _ptp_config.value('input_b57a377467'))
