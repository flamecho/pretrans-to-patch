raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
TAIL = bytes.fromhex('1ef907874c1ec70947741ed308905e')
c = CDAR('romfs/DATA_ORG.BIN')
d = c.data(914)
terms = []
for r in range(400):
    off = 102336 + r * 64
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
        continue
    reading = ''
    for k in range(4 + len(term_b) + 1, 56):
        b = rec[k]
        if 129 <= b <= 131:
            e = k
            while e < 56 and rec[e] != 0:
                e += 2 if 129 <= rec[e] <= 159 or 224 <= rec[e] <= 239 else 1
            try:
                s = rec[k:e].decode('cp932').strip(' \u3000')
            except:
                s = ''
            if s and re.match('^[\\u3040-\\u309f\\u30a0-\\u30ffー]+$', s) and (len(s) > len(reading)):
                reading = s
    key = ''
    m = re.search(b'[\\xb1-\\xdd]{2,}', rec[40:64])
    if m:
        try:
            key = m.group().decode('cp932')
        except:
            pass
    terms.append((r + 1, term, reading, key))
tmap = {t[0]: t for t in terms}
print('terms:', len(terms), 'readings:', sum((1 for t in terms if t[2])))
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
KNOWN = [(1, 305), (2, 464), (17, 37), (22, 181), (48, 92), (210, 153), (224, 157), (268, 169), (277, 33), (279, 502), (282, 274), (381, 221), (386, 137), (252, 447)]
print()
for sortname, fn in [('reading', lambda t: tmap[t][2] or 'zzz'), ('key', lambda t: tmap[t][3] or 'zzz'), ('term', lambda t: tmap[t][1])]:
    rows = []
    for tid, e in KNOWN:
        rows.append((fn(tid), tmap[tid][1], tid, slot.get(e, -1)))
    rows.sort(key=lambda r: r[0].encode('cp932'))
    sl = [r[3] for r in rows]
    viol = sum((1 for i in range(len(sl) - 1) if sl[i] > sl[i + 1]))
    print(f'== sort by {sortname}: {viol} violations / {len(sl) - 1}')
    print('   ', [(r[1], r[3]) for r in rows])
