raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
from PIL import Image
d = open(_ptp_config.value('input_44b05baa4e'), 'rb').read()
cnt = struct.unpack_from('<I', d, 4)[0]
o = 8
entries = []
for i in range(cnt):
    off = struct.unpack_from('<I', d, o)[0]
    sz = struct.unpack_from('<I', d, o + 4)[0]
    entries.append((off, sz))
    o += 8
e0off, e0sz = entries[0]
print('entry0', e0off, e0sz)
e0 = d[e0off:e0off + e0sz]
rec = e0[320:320 + 26112]
print('rec len', len(rec))
dims8 = [(192, 136), (96, 272), (136, 192), (544, 48), (272, 96), (128, 204)]
for w, h in dims8:
    if w * h != len(rec):
        print('skip', w, h, 'product', w * h)
        continue
    im = Image.frombytes('L', (w, h), rec)
    im.save(f"{_ptp_config.value('input_b5f88a9954')}{w}x{h}.png")
    print('saved 8bpp', w, h)
rem = rec[3093:]
for w, h in [(136, 169), (169, 136), (192, 120)]:
    if w * h <= len(rem):
        im = Image.frombytes('L', (w, h), rem[:w * h])
        im.save(f"{_ptp_config.value('input_4e77fc5426')}{w}x{h}.png")
        print('saved rem', w, h)
print('done')
