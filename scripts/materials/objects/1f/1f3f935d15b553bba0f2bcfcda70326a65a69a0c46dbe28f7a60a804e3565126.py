"""穷举搜索 (termID, descEntryIdx) 映射表 — ORG/PK/CMN 全条目"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
PAIRS = [(1, 305), (2, 464), (22, 181), (48, 92), (210, 153), (224, 157), (268, 169), (279, 502), (282, 274), (381, 221), (386, 137)]

def patterns_for(t, d):
    pats = []
    pats.append(('HH-td', struct.pack('<HH', t, d)))
    pats.append(('HH-dt', struct.pack('<HH', d, t)))
    pats.append(('II-td', struct.pack('<II', t, d)))
    pats.append(('II-dt', struct.pack('<II', d, t)))
    pats.append(('BE-HH-td', struct.pack('>HH', t, d)))
    pats.append(('BE-HH-dt', struct.pack('>HH', d, t)))
    return pats

def scan(name):
    if not os.path.exists(name):
        print('skip (missing):', name)
        return
    c = CDAR(name)
    print(f'==== {name} ({c.count} entries)')
    hits = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if len(d) < 8 or len(d) > 2000000:
            continue
        if d[:4] == b'GT1G':
            continue
        for t, de in PAIRS:
            for pname, pat in patterns_for(t, de):
                k = d.find(pat)
                if k >= 0:
                    hits.append((i, t, de, pname, k, len(d)))
    print(f'  total hits: {len(hits)}')
    for h in hits[:60]:
        i, t, de, pname, k, L = h
        print(f'   e{i} ({pname}) t={t} d={de} @{hex(k)} len={L}')

def array_scan(name):
    if not os.path.exists(name):
        return
    c = CDAR(name)
    print(f'==== ARRAY {name}')
    cands = [('arr[1..2]=(305,464)', struct.pack('<HHHH', 305, 464, 0, 0)[:4]), ('arr[1..2]-1', struct.pack('<HH', 304, 463)), ('arr[1..2]+1', struct.pack('<HH', 306, 465))]
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if d[:4] == b'GT1G':
            continue
        for pname, pat in cands:
            k = d.find(pat)
            if k >= 0:
                print(f'   e{i} [{pname}] @{hex(k)} ctx={d[max(0, k - 16):k + 24].hex()}')
for n in ['romfs/DATA_ORG.BIN', 'upd_romfs/DATA_PK.BIN', 'romfs/DATA_CMN.BIN']:
    scan(n)
    array_scan(n)
