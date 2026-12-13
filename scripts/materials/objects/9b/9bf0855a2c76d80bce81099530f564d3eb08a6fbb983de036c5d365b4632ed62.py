raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
base = d.rfind('ダリウス'.encode('cp932')) - 4
print('term table base:', hex(base))
terms = []
r = 0
while True:
    off = base + r * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    hdr = struct.unpack('<I', rec[0:4])[0]
    term_b = rec[4:24].split(b'\x00')[0]
    try:
        term = term_b.decode('cp932')
    except:
        term = None
    terms.append((r, hdr, term))
    r += 1
    if r > 800:
        break
from collections import Counter
print('hdr counts:', Counter((t[1] for t in terms)))
print()
print('=== 用語表 (ID | hdr | term) 前 120 ===')
for r, hdr, term in terms[:120]:
    print(f'  {r + 1:4d} {hdr} {term}')
descs = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if len(dd) > 4000 or len(dd) < 20:
        continue
    if not dd.endswith(TAIL):
        continue
    ins = walk_safe(dd)
    texts = [x[3].rstrip(b'\x00').decode('cp932', errors='replace') for x in ins if x[3] is not None]
    if len(texts) == 1:
        descs.append((i, texts[0].replace('\n', '|')))
print()
print(f'=== 解说条目 {len(descs)} 件, 前 60 ===')
for slot, (i, t) in enumerate(descs[:60]):
    print(f'  #{slot:3d} e{i:5d}: {t[:66]}')
