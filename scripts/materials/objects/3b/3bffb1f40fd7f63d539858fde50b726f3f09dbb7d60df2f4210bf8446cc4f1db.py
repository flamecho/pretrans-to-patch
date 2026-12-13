raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))

def cooc(d, pa, pb, window=32):
    res = []
    i = 0
    L = len(d)
    la, lb = (len(pa), len(pb))
    while True:
        k = d.find(pa, i)
        if k < 0:
            break
        lo = max(0, k - window)
        hi = min(L, k + la + window)
        j = d.find(pb, lo, hi)
        if j >= 0:
            res.append((k, j))
        i = k + 1
    return res
tests = [('305', struct.pack('<H', 305), '464', struct.pack('<H', 464)), ('464', struct.pack('<H', 464), '305', struct.pack('<H', 305)), ('181', struct.pack('<H', 181), '92', struct.pack('<H', 92)), ('92', struct.pack('<H', 92), '181', struct.pack('<H', 181))]
for name in ['romfs/DATA_ORG.BIN', 'upd_romfs/DATA_PK.BIN', 'romfs/DATA_CMN.BIN']:
    if not os.path.exists(name):
        continue
    c = CDAR(name)
    print(f'==== {name}')
    cnt = 0
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if len(d) < 8 or len(d) > 3000000:
            continue
        if d[:4] == b'GT1G':
            continue
        for la, pa, lb, pb in tests:
            for k, j in cooc(d, pa, pb)[:2]:
                print(f'   e{i}: {la}@{hex(k)} .. {lb}@{hex(j)} ctx={d[max(0, min(k, j) - 8):max(k, j) + 16].hex()}')
                cnt += 1
        if cnt > 30:
            break
