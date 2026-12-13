raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('story/SCRIPT/104.DAT', 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]
for base in range(579680, 579936, 16):
    print('%06x' % base, d[base:base + 16].hex(), ' '.join(('%08x' % u(base + i) for i in range(0, 16, 4))))
