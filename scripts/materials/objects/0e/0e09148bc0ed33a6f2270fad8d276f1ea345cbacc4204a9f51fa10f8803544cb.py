raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')
BASE = 65696 * 2048
SIZE = 884342784

def rd(off, n):
    iso.f.seek(BASE + off)
    return iso.f.read(n)
h = rd(0, 16)
print('magic', h[:8], 'u32@8', struct.unpack_from('<I', h, 8)[0], 'u32@12', struct.unpack_from('<I', h, 12)[0])
cnt = struct.unpack_from('<I', h, 8)[0]
buf = rd(16, 32 * 80)
for i in range(80):
    r = buf[i * 32:i * 32 + 32]
    nm = r[:24].split(b'\x00')[0]
    a, b = struct.unpack_from('<II', r, 24)
    print(i, nm.decode('latin1'), hex(a), a, hex(b), b)
