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
d = c.data(1302)
base = 143484

def term(tid):
    off = 143420 if tid == 0 else base + (tid - 1) * 64
    if off + 64 > len(d):
        return None
    t = d[off:off + 64][4:24].split(b'\x00')[0]
    if not t:
        return None
    try:
        return t.decode('cp932')
    except:
        return None
rows = []
for k in range(n):
    e = h2e.get(hlist[k])
    if e is None:
        continue
    d2 = c.data(e)
    if not (len(d2) < 4000 and len(d2) >= 20 and d2.endswith(TAIL)):
        continue
    rows.append(uarr[k] - BASE)
rows = sorted(set((t for t in rows if t >= 0)))
print('total', len(rows))
print('tids 395..520 with term:')
for t in rows:
    if 395 <= t <= 520:
        print(f'  tid {t}: {term(t)}')
print('all tids >=1198:', [t for t in rows if t >= 1198][:40])
