"""查找 [n][hash*u32 x n][u16 x n] 结构的条目（映射表）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))

def find_tables(path):
    c = CDAR(path)
    hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
    hset = set(hashes)
    res = []
    for i in range(c.count):
        o, ds, s = c.entries[i]
        try:
            dd = c.data(i)
        except Exception:
            continue
        if len(dd) < 8:
            continue
        n = struct.unpack_from('<I', dd, 0)[0]
        if not 50 < n < 5000:
            continue
        if 4 + 6 * n != len(dd):
            continue
        hlist = struct.unpack_from(f'<{n}I', dd, 4)
        hit = sum((1 for h in hlist[:200] if h in hset))
        if hit >= 150:
            res.append((i, n, hit, len(hset)))
    return (c, res)
c, r = find_tables('romfs/DATA_ORG.BIN')
print('ORG tables:', r)
c2, r2 = find_tables('upd_romfs/DATA_PK.BIN')
print('PK tables:', r2)
