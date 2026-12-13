raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
sys.path.insert(0, '.')
from vm import blocks, strpool, stbl, decode
b = open('dcvm1.bin', 'rb').read()
bl = blocks(b)
seg, ss = strpool(b, bl)
tbl, n = stbl(b, bl)
print('STBL n', n)
for i, o in enumerate(tbl):
    e = seg.find(b'\x00', o)
    s = seg[o:e].decode('cp932', 'replace')
    print(i, o, repr(s))
