raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
base = 102336
terms = []
for r in range(400):
    off = base + r * 64
    if off + 64 > len(d):
        break
    rec = d[off:off + 64]
    hdr = struct.unpack('<I', rec[0:4])[0]
    term_b = rec[4:24].split(b'\x00')[0]
    try:
        term = term_b.decode('cp932')
    except:
        term = ''
    if hdr != 16777216 or not term:
        terms.append(None)
        continue
    key = ''
    m = re.search(b'[\\xb1-\\xdd]{2,}', rec[40:64])
    if m:
        try:
            key = m.group().decode('cp932')
        except:
            key = ''
    terms.append((r + 1, term, key))
ok = [t for t in terms if t]
print('terms:', len(ok))
print('with key:', sum((1 for t in ok if t[2])))
for t in ok[:10]:
    print('  ', t)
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
        descs.append((i, texts[0].replace('\n', '')))
slot = {e: n for n, (e, t) in enumerate(descs)}
print('descs:', len(descs))
KNOWN = [(1, 305), (2, 464), (17, 37), (22, 181), (48, 92), (210, 153), (224, 157), (268, 169), (277, 33), (279, 502), (282, 274), (381, 221), (386, 137)]
tmap = {t[0]: t for t in ok}
print()
print('== 已知配对按 key 排序 ==')
rows = []
for tid, e in KNOWN:
    key = tmap[tid][2] if tid in tmap else '?'
    rows.append((key, tmap[tid][1] if tid in tmap else '?', tid, slot.get(e, -1), e))
rows.sort(key=lambda r: r[0].encode('cp932'))
for key, term, tid, s, e in rows:
    print(f'  key={key:8s} term={term:12s} id={tid:4d} slot={s:3d} e={e}')
sl = [r[3] for r in rows]
viol = sum((1 for i in range(len(sl) - 1) if sl[i] > sl[i + 1]))
print('violations:', viol, '/', len(sl) - 1)
