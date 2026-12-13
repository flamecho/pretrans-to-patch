raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, zlib, collections
sys.path.insert(0, 'tools')
from iso9660 import ISO
iso = ISO('_src_hetalia/hetalia.iso')
BASE = 65696 * 2048

def rd(o, n):
    iso.f.seek(BASE + o)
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
ext = collections.Counter()
samples = {}
for nm, sz, off in dat:
    d = rd(off, sz)
    try:
        out = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(d[12:])
    except Exception as e:
        ext['GZFAIL'] += 1
        continue
    if out[:8] != b'DSARC FL':
        ext['NOTDSARC:' + out[:8].hex()] += 1
        continue
    n = struct.unpack_from('<I', out, 8)[0]
    for i in range(n):
        r = out[16 + i * 48:16 + (i + 1) * 48]
        sub = r[:40].split(b'\x00')[0].decode('latin1')
        e2 = sub.rsplit('.', 1)[-1].upper()
        ext[e2] += 1
        samples.setdefault(e2, []).append((nm, sub))
print(ext.most_common())
for k, v in samples.items():
    print(k, v[:4])
