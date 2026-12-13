raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
BASE = 483
for path in ('romfs/DATA_ORG.BIN', 'upd_romfs/DATA_PK.BIN'):
    c = CDAR(path)
    hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
    h2e = {}
    for e in range(c.count):
        h2e.setdefault(hashes[e], e)
    mi = None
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
            mi = i
            uarr = struct.unpack_from(f'<{n}H', dd, 4 + 4 * n)
            break
    tids = []
    for i in range(n):
        e = h2e.get(hlist[i])
        if e is None:
            continue
        try:
            d2 = c.data(e)
        except:
            continue
        if not (len(d2) < 4000 and len(d2) >= 20 and d2.endswith(TAIL)):
            continue
        tids.append(uarr[i] - BASE)
    tids = [t for t in tids if t >= 0]
    print(path, 'mapentry', mi, 'valid tids', len(tids), 'min', min(tids), 'max', max(tids))
    st = set(tids)
    gaps = [k for k in range(0, max(tids) + 1) if k not in st]
    print('  gaps:', gaps[:40], '...' if len(gaps) > 40 else '', 'total gaps', len(gaps))
