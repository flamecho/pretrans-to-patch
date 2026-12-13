"""构建 e914[0x18fc0] 表1(393,0x40) 与 e914[0x20f80] 表3(0x34)，
以及 desc 条目列表(slot=CDAR索引序)，检验三种排序假说。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
MANUAL = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)

def dec(b):
    try:
        return b.decode('cp932')
    except:
        return b.decode('cp932', 'replace')
t1 = []
for r in range(400):
    off = 102336 + r * 64
    rec = d[off:off + 64]
    if struct.unpack('<I', rec[0:4])[0] != 16777216:
        break
    term = rec[4:24].split(b'\x00')[0]
    if not term:
        break
    t1.append(dec(term))
print('table1 count =', len(t1))
t3 = []
for r in range(2000):
    off = 135040 + r * 52
    if off + 52 > len(d):
        break
    rec = d[off:off + 52]
    if struct.unpack('<I', rec[0:4])[0] != 16777216:
        break
    term = rec[4:28].split(b'\x00')[0]
    t3.append(dec(term) if term else '')
print('table3 count =', len(t3))
print('t3 first 20:', t3[:20])
print('t3 last 5:', t3[-5:])
descs = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except:
        continue
    if len(dd) > 4000 or len(dd) < 20:
        continue
    if not dd.endswith(TAIL):
        continue
    descs.append(i)
print('desc entries =', len(descs))
slot = {e: n for n, e in enumerate(descs)}
print()
print('anchor | tid | term1[tid-1] | slot | t3[slot]')
for e, tid in sorted(MANUAL.items()):
    s = slot.get(e, -1)
    term1 = t1[tid - 1] if tid - 1 < len(t1) else '?'
    term3 = t3[s] if 0 <= s < len(t3) else '?'
    ok1 = 'OK' if term1 == term3 else ''
    print(f'  {e:4d} | {tid:4d} | {term1:12s} | {s:4d} | {term3:12s} {ok1}')
