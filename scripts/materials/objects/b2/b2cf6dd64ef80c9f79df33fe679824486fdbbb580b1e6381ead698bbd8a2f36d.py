raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
ANCH = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
h2tid = {hashes[e]: ANCH[e] for e in ANCH}
dd = c.data(2001)
print('len', hex(len(dd)))
offs = {}
for h, tid in h2tid.items():
    j = dd.find(struct.pack('<I', h))
    offs[j] = (h, tid)
print('anchor hash offsets:', sorted(offs.items()))
print()
print('=== raw dump 0x00 - 0x200 ===')
for o in range(0, 512, 16):
    r = dd[o:o + 16]
    u = struct.unpack_from('<4I', dd, o)
    notes = []
    for k in range(4):
        v = u[k]
        if v in h2tid:
            notes.append(f'+{o + k:#x}:HASH(tid{h2tid[v]})')
        elif 0 < v < 500:
            notes.append(f'+{o + k:#x}:{v}')
    print(f'{o:#06x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  | ' + ' '.join(notes))
