raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections, re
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
dat = [e for e in ents if e[0].endswith('.DAT')]
pref = collections.Counter((e[0].split('0_')[0] for e in dat))
print('DAT prefixes:', pref.most_common(30))
print('sample JPN:', [e[0] for e in dat if e[0].startswith('JPN')][:20])
print('sample all DAT names tail:', [e[0] for e in dat[-20:]])
d = rd(*[dat[0][2], dat[0][1]])
print(dat[0][0], len(d))
for i in range(0, 256, 16):
    row = d[i:i + 16]
    print('%06x  %s  %s' % (i, ' '.join(('%02x' % b for b in row)), ''.join((chr(b) if 32 <= b < 127 else '.' for b in row))))
