raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
h2e = {}
for e in range(c.count):
    h2e.setdefault(hashes[e], e)
ANCH = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
dd = c.data(2001)
n = struct.unpack_from('<I', dd, 0)[0]
print('n =', n, hex(n))
hlist = struct.unpack_from(f'<{n}I', dd, 4)
u16off = 4 + 4 * n
print('u16 array offset =', hex(u16off), 'remaining =', len(dd) - u16off)
uarr = struct.unpack_from(f'<{(len(dd) - u16off) // 2}H', dd, u16off)
print('u16 array len =', len(uarr))
for e, tid in sorted(ANCH.items()):
    h = hashes[e]
    try:
        idx = hlist.index(h)
    except ValueError:
        print(f'entry {e} tid {tid}: hash NOT in list')
        continue
    uv = uarr[idx] if idx < len(uarr) else None
    print(f'entry {e} tid {tid}: listidx={idx} u16={uv}')
print()
print('--- check: does uarr[i] == tid for anchors? ---')
ok = 0
for e, tid in ANCH.items():
    h = hashes[e]
    try:
        idx = hlist.index(h)
    except ValueError:
        continue
    if uarr[idx] == tid:
        ok += 1
print('matches', ok, '/', len(ANCH))
