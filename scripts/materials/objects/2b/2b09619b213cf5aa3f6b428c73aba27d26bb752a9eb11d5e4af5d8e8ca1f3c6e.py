raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
import struct
d = open(_ptp_config.value('input_2e437d89ed'), 'rb').read()
e0 = d[64:446592]
pal = e0[:64]
px = e0[64:]
print('px len', len(px), '512x872 =', 512 * 872)
palimg = []
for i in range(16):
    b, g, r, a = pal[i * 4:i * 4 + 4]
    palimg.append((r, g, b, a))
im = Image.new('RGBA', (512, 872))
pdd = im.load()
for y in range(872):
    row = px[y * 512:(y + 1) * 512]
    for x in range(512):
        idx = row[x]
        if idx < 16:
            pdd[x, y] = palimg[idx]
        else:
            pdd[x, y] = (255, 0, 255, 255)
im.save(_ptp_config.value('input_1e4fd4d580'))
print('saved')
im2 = Image.frombytes('L', (512, 872), px)
im2.save(_ptp_config.value('input_0cd1af618b'))
print('saved gray')
