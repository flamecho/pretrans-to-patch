raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image
b = open(_ptp_config.value('input_a52b90007b'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
row = b[32 + 32:32 + 64]
eo, eds = struct.unpack_from('<ii', row, 0)
w = 56
h = 128
px = np.frombuffer(b[dataOffset + eo:dataOffset + eo + eds], dtype=np.uint8).reshape(h, w)
rgba = pal[px]
img = Image.frombytes('RGBA', (w, h), rgba.tobytes())
bg = Image.new('RGBA', (w, h), (255, 255, 255, 255))
bg.alpha_composite(img)
bg.resize((w * 3, h * 3), Image.NEAREST).save(_ptp_config.value('input_a460f68e6b'))
print('saved linear')
