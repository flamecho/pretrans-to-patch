raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('story/SCRIPT/0.DAT', 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]

def rec(p):
    if not 0 < p < len(d) - 16:
        return None
    a, b, c, L = (u(p), u(p + 4), u(p + 8), u(p + 12))
    if a != 0 or c != 1 or L > 2048 or (p + 16 + L > len(d)) or (b != L // 4):
        return ('sig-mismatch', a, b, c, L)
    return (a, b, c, L, d[p + 16:p + 16 + L])
for p in (3616, 3636, 3656, 3676, 3896, 3916, 4092, 4168, 4188, 4404, 4424, 5300, 5320):
    r = rec(p)
    if r and len(r) == 5:
        print(hex(p), r[:4], repr(r[4].decode('cp932', 'replace')))
    else:
        print(hex(p), r)
