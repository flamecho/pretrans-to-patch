raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))

def find_u16_runs(d, lo=1, hi=2000, minrun=40):
    """找连续 minrun 个 u16 值都落在 [lo,hi] 的区间"""
    res = []
    i = 0
    L = len(d) - 1
    run_start = None
    run_len = 0
    while i < L:
        v = struct.unpack_from('<H', d, i)[0]
        if lo <= v <= hi:
            if run_start is None:
                run_start = i
                run_len = 0
            run_len += 1
        else:
            if run_start is not None and run_len >= minrun:
                res.append((run_start, run_len, d[run_start:run_start + run_len * 2]))
            run_start = None
            run_len = 0
        if run_start is not None and run_len >= minrun and (run_len < 1000):
            i += 2
        else:
            i += 1 if run_start is None else 2
    if run_start is not None and run_len >= minrun:
        res.append((run_start, run_len, d[run_start:run_start + run_len * 2]))
    return res
for name in ['romfs/DATA_CMN.BIN', 'romfs/DATA_ORG.BIN', 'upd_romfs/DATA_PK.BIN']:
    if not os.path.exists(name):
        continue
    c = CDAR(name)
    print(f'==== {name}')
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if len(d) < 100 or len(d) > 2000000:
            continue
        if d[:4] == b'GT1G':
            continue
        runs = find_u16_runs(d, 1, 2000, 60)
        for off, n, blob in runs:
            vals = struct.unpack('<%dH' % n, blob)
            print(f'   e{i} @{hex(off)} len={n}: {vals[:24]}...')
