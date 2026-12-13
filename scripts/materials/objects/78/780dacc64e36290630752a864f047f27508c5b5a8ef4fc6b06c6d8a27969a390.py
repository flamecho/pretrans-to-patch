"""PK: 标定 BASE，生成 用語->解説 映射。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
PK_BIN = 'upd_romfs/DATA_PK.BIN'
PK_TERMBASE = 143484
PK_TID0 = 143420
c = CDAR(PK_BIN)
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
h2e = {}
for e in range(c.count):
    h2e.setdefault(hashes[e], e)
dfull = c.data(1302)

def termname(tid):
    if tid == 0:
        off = PK_TID0
    elif tid >= 1:
        off = PK_TERMBASE + (tid - 1) * 64
    else:
        return None
    if off + 64 > len(dfull):
        return None
    rec = dfull[off:off + 64]
    if tid >= 1 and struct.unpack_from('<I', rec, 0)[0] != 16777216:
        return None
    t = rec[4:24].split(b'\x00')[0]
    if not t:
        return None
    try:
        return t.decode('cp932')
    except:
        return None
descs = {}
for i in range(c.count):
    try:
        dd2 = c.data(i)
    except Exception:
        continue
    if len(dd2) > 4000 or len(dd2) < 20:
        continue
    if not dd2.endswith(TAIL):
        continue
    ins = walk_safe(dd2)
    t = ''.join((x[3].rstrip(b'\x00').decode('cp932', 'replace') for x in ins if x[3] is not None))
    descs[i] = t
print('PK desc entries =', len(descs))
dd = c.data(2875)
n = struct.unpack_from('<I', dd, 0)[0]
hlist = struct.unpack_from(f'<{n}I', dd, 4)
uarr = struct.unpack_from(f'<{n}H', dd, 4 + 4 * n)
print('PK n =', n)
epair = []
for i in range(n):
    e = h2e.get(hlist[i])
    if e in descs:
        epair.append((uarr[i], e))
print('pairs with desc =', len(epair))
best = None
for BASE in range(0, 3000):
    sc = 0
    for uv, e in epair:
        tid = uv - BASE
        tn = termname(tid)
        if tn and len(tn) >= 2 and (tn in descs[e]):
            sc += 1
    if best is None or sc > best[1]:
        best = (BASE, sc)
print('best BASE =', best)
BASE = best[0]
for uv, e in sorted(epair, key=lambda x: x[0])[:30]:
    tid = uv - BASE
    print(f'uv={uv} tid={tid} term={termname(tid)} | {descs[e][:36]}')
