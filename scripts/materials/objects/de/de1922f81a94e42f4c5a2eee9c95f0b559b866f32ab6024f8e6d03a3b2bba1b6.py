"""搜索候选映射数组：连续 N 个 u16 值都 <= 420，且多为不同值。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
N = 380
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    L = len(dd)
    if L < N * 2:
        continue
    hits = []
    for base in range(0, min(L - N * 2, 262144), 2):
        vals = struct.unpack_from(f'<{N}H', dd, base)
        mx = max(vals)
        if mx > 420:
            continue
        dist = len(set(vals))
        if dist >= 300:
            hits.append((base, mx, dist))
    if hits:
        print(f'entry {i}: {len(hits)} candidate arrays')
        for base, mx, dist in hits[:5]:
            print(f'   base={base:#x} max={mx} distinct={dist}')
