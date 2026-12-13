raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
import struct
im = (WORK / 'main.flat').read_bytes()
mod = struct.unpack_from('<I', im, 4)[0]
dyn = mod + struct.unpack_from('<i', im, mod + 4)[0]
tags = {}
for t, v in struct.iter_unpack('<QQ', im[dyn:dyn + 384]):
    if not t:
        break
    tags[t] = v
rels = {a: v for a, k, v in struct.iter_unpack('<QQq', im[tags[7]:tags[7] + tags[8]]) if k == 1027}
for i in range(51):
    off = rels[3027280 + 8 * i]
    print(i, hex(i), im[off:im.index(0, off)].decode())
