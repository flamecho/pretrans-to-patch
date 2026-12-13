"""强约束搜索（跳过 >4MB 的大条目）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
ANCH = [305, 464, 37, 181, 92, 153, 157, 169, 33, 502, 274, 221, 137]
pats = {v: struct.pack('<H', v) for v in ANCH}
c = CDAR('romfs/DATA_ORG.BIN')
scanned = 0
for i in range(c.count):
    o, ds, s = c.entries[i]
    if ds > 4000000:
        continue
    try:
        dd = c.data(i)
    except Exception:
        continue
    scanned += 1
    if len(dd) < 20:
        continue
    pos = []
    for v, p in pats.items():
        st = 0
        while True:
            j = dd.find(p, st)
            if j < 0:
                break
            pos.append((j, v))
            st = j + 1
    if len(pos) < 10:
        continue
    pos.sort()
    for a in range(len(pos)):
        win = pos[a][0] + 6000
        sub = [x for x in pos[a:] if x[0] < win]
        dvals = set((v for _, v in sub))
        if len(dvals) >= 10:
            print(f'entry {i}: window@{pos[a][0]:#x} distinct={len(dvals)} n={len(sub)}')
            print('   values:', sorted(dvals))
            print('   detail:', [(hex(o), v) for o, v in sub][:20])
            break
print('done, scanned', scanned)
