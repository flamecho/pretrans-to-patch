raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')
BASE = 65696 * 2048

def rd(off, n):
    iso.f.seek(BASE + off)
    return iso.f.read(n)
cnt = struct.unpack_from('<I', rd(0, 16), 8)[0]
tab = rd(16, 32 * cnt)
ents = []
for i in range(cnt):
    r = tab[i * 32:(i + 1) * 32]
    nm = r[:24].split(b'\x00')[0].decode('latin1')
    sz, off = struct.unpack_from('<II', r, 24)
    ents.append((nm, sz, off))
import re
c = collections.Counter()
for nm, s, o in ents:
    ext = nm.rsplit('.', 1)[-1] if '.' in nm else '(none)'
    c[ext] += 1
print(c.most_common())
print('--- non-media, non-mpb ---')
seen = 0
for nm, s, o in ents:
    ext = nm.rsplit('.', 1)[-1] if '.' in nm else ''
    if ext in ('VAG', 'AT3', 'MPB', 'GIM', 'PMF', 'PNG'):
        continue
    print(nm, s, hex(o))
    seen += 1
    if seen > 120:
        break
