"""按 CDAR 索引列出 desc 条目前 30 条，并匹配表1 词。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)

def dec(b):
    try:
        return b.decode('cp932')
    except:
        return b.decode('cp932', 'replace')
t1 = []
for r in range(500):
    off = 102336 + r * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    if struct.unpack('<I', rec[0:4])[0] != 16777216:
        break
    t1.append(dec(rec[4:24].split(b'\x00')[0]))
print('table1 count =', len(t1))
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
    ins = walk_safe(dd)
    txt = ''.join((x[3].rstrip(b'\x00').decode('cp932', 'replace') for x in ins if x[3] is not None))
    descs.append((i, txt.replace('\n', '／')))
print('desc count =', len(descs))
print()
print('slot | entry | matched term | text')
for n, (e, txt) in enumerate(descs[:40]):
    cands = [(k + 1, t) for k, t in enumerate(t1) if len(t) >= 2 and t in txt]
    m = '/'.join((f'{tid}:{t}' for tid, t in cands[:3])) if cands else '-'
    print(f'{n:4d} | {e:5d} | {m:28s} | {txt[:50]}')
