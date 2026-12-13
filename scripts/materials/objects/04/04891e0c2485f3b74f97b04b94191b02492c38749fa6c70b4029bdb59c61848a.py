raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
ANCH = [305, 464, 37, 181, 92, 153, 157, 169, 33, 502, 274, 221, 137]
pats = {v: struct.pack('<H', v) for v in ANCH}
c = CDAR('romfs/DATA_ORG.BIN')
dd = c.data(2001)
pos = []
for v, p in pats.items():
    st = 0
    while True:
        j = dd.find(p, st)
        if j < 0:
            break
        pos.append((j, v))
        st = j + 1
pos.sort()
print('total matches', len(pos))
for o, v in pos:
    print(f'  {o:#06x} -> {v}   ctx: {dd[o - 4:o + 6].hex()}')
