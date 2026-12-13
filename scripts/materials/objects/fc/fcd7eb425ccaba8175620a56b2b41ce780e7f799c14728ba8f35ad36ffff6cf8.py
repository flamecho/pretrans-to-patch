raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('story/SCRIPT/0.DAT', 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]

def rec(o):
    a, b, c, L = (u(o), u(o + 4), u(o + 8), u(o + 12))
    t = d[o + 16:o + 16 + L]
    return (a, b, c, L, t)
for o in (456, 520, 584, 684, 704):
    a, b, c, L, t = rec(o)
    print(hex(o), a, b, c, L, repr(t.decode('cp932', 'replace')))
    print('   utf8:', repr(t.decode('utf-8', 'replace')))
