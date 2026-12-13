raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
BASE = 483
c = CDAR('upd_romfs/DATA_PK.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
h2e = {}
for e in range(c.count):
    h2e.setdefault(hashes[e], e)
for i in range(c.count):
    o, ds, s = c.entries[i]
    if ds > 2000000:
        continue
    dd = c.data(i)
    if len(dd) < 8:
        continue
    n = struct.unpack_from('<I', dd, 0)[0]
    if not 50 < n < 6000:
        continue
    if 4 + 6 * n != len(dd):
        continue
    hlist = struct.unpack_from(f'<{n}I', dd, 4)
    if sum((1 for h in hlist[:300] if h in set(hashes))) >= 200:
        uarr = struct.unpack_from(f'<{n}H', dd, 4 + 4 * n)
        break
print('map entry', i, 'n', n)
tids = []
for k in range(n):
    e = h2e.get(hlist[k])
    if e is None:
        continue
    d2 = c.data(e)
    if not (len(d2) < 4000 and len(d2) >= 20 and d2.endswith(TAIL)):
        continue
    tids.append(uarr[k] - BASE)
tids = [t for t in tids if t >= 0]
print('valid tids', len(tids), 'max', max(tids))
d = c.data(1302)
base = 143484
tmap = {}
for r in range(1200):
    off = base - 64 + r * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    t = rec[4:24].split(b'\x00')[0]
    if t:
        try:
            tmap[r] = t.decode('cp932')
        except:
            pass
print('terms parsed', len(tmap), 'max slot', max(tmap))
miss = [t for t in sorted(tids) if t not in tmap]
print('tids with desc but NO term:', len(miss))
print(miss[:60])
print()
print('term at slots 400..420:', [(k, tmap.get(k)) for k in range(400, 421)])
