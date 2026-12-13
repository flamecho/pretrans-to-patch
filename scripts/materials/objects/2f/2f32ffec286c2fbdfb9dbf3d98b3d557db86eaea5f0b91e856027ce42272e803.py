"""在所有条目中找 13 个锚点 desc 索引值的聚集区（= 候选映射表）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
ANCH = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
vals = set(ANCH)
c = CDAR('romfs/DATA_ORG.BIN')
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    pos = []
    for p in range(0, len(dd) - 1):
        v = dd[p] | dd[p + 1] << 8
        if v in vals:
            pos.append((p, v))
    if len(pos) < 6:
        continue
    for a in range(len(pos)):
        win = pos[a][0] + 3000
        sub = [x for x in pos[a:] if x[0] < win]
        dvals = set((v for _, v in sub))
        if len(dvals) >= 7:
            print(f'entry {i}: window@{pos[a][0]:#x} len~{win - pos[a][0]} distinct={len(dvals)} n={len(sub)}')
            print('   values:', sorted(dvals))
            break
