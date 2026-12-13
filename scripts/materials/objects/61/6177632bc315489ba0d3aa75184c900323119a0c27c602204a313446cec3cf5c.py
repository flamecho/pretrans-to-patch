"""用 entry 2001 的 (hash, index) 对，index = tid + BASE 生成映射。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
BASE = 483
c = CDAR('romfs/DATA_ORG.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
h2e = {}
for e in range(c.count):
    h2e.setdefault(hashes[e], e)
dd = c.data(2001)
n = struct.unpack_from('<I', dd, 0)[0]
hlist = struct.unpack_from(f'<{n}I', dd, 4)
uarr = struct.unpack_from(f'<{n}H', dd, 4 + 4 * n)
d914 = c.data(914)

def termname(tid):
    off = 102336 + (tid - 1) * 64
    if off + 64 > len(d914):
        return '??'
    rec = d914[off:off + 64]
    return rec[4:24].split(b'\x00')[0].decode('cp932', 'replace')

def desctext(e):
    dd2 = c.data(e)
    ins = walk_safe(dd2)
    return ''.join((x[3].rstrip(b'\x00').decode('cp932', 'replace') for x in ins if x[3] is not None))
mapped = {}
for i in range(n):
    h = hlist[i]
    e = h2e.get(h)
    if e is None:
        continue
    try:
        dd2 = c.data(e)
    except Exception:
        continue
    if not (len(dd2) < 4000 and len(dd2) >= 20 and dd2.endswith(TAIL)):
        continue
    tid = uarr[i] - BASE
    mapped[e] = tid
print('mapped desc entries =', len(mapped))
print()
ANCH = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
ok = 0
for e, tid in sorted(ANCH.items()):
    got = mapped.get(e)
    flag = 'OK' if got == tid else 'MISMATCH'
    if got == tid:
        ok += 1
    print(f"entry {e}: expect tid {tid} ({termname(tid)}), got {got} ({(termname(got) if got else '?')}) {flag}")
print(f'anchor ok = {ok}/13')
print()
print('--- sample mappings (first 40) ---')
for k, e in enumerate(sorted(mapped, key=lambda x: mapped[x])):
    tid = mapped[e]
    print(f'tid {tid:3d} {termname(tid):14s} <- entry {e:4d} | {desctext(e)[:40]}')
    if k >= 39:
        break
