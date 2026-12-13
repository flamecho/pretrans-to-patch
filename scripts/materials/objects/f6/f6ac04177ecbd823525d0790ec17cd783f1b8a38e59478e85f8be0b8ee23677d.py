"""快速版：用 bytes.find 找锚点值聚集区。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
ANCH = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
pats = {v: struct.pack('<H', v) for v in ANCH}
c = CDAR('romfs/DATA_ORG.BIN')
found_any = False
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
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
    if len(pos) < 6:
        continue
    pos.sort()
    for a in range(len(pos)):
        win = pos[a][0] + 4000
        sub = [x for x in pos[a:] if x[0] < win]
        dvals = set((v for _, v in sub))
        if len(dvals) >= 7:
            found_any = True
            print(f'entry {i}: window@{pos[a][0]:#x} span~{win - pos[a][0]} distinct={len(dvals)} n={len(sub)}')
            print('   values:', sorted(dvals))
            print('   offsets:', [hex(x[0]) for x in sub][:20])
            break
if not found_any:
    print('no cluster found')
