raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
slot_tid = {5: 277, 6: 17, 13: 48, 19: 386, 22: 210, 23: 224, 24: 268, 25: 22, 30: 381, 36: 282, 42: 1, 59: 2, 64: 279}
frags = []
for s in sorted(slot_tid):
    if s + 1 in slot_tid:
        frags.append(struct.pack('<HH', slot_tid[s], slot_tid[s + 1]))
        frags.append(struct.pack('<II', slot_tid[s], slot_tid[s + 1]))
print('frag patterns:')
for f in frags:
    print('  ', f.hex())
c = CDAR('romfs/DATA_ORG.BIN')
for f in frags:
    hits = []
    for i in range(c.count):
        try:
            dd = c.data(i)
        except Exception:
            continue
        st = 0
        while True:
            j = dd.find(f, st)
            if j < 0:
                break
            hits.append((i, j))
            st = j + 1
    if hits:
        print(f'{f.hex()}: {len(hits)} hits -> {hits[:10]}')
