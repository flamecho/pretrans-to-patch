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
    tend = 24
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
    kb = rec[48:64]
    m = re.match(b'[\\xb1-\\xdd]+', kb)
    if m:
        try:
            key = m.group().decode('cp932')
        except:
            key = ''
    terms.append((r + 1, term, reading, key))
print('terms parsed:', sum((1 for t in terms if t)))
for t in terms[:8]:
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
anchors = []
for e, txt in descs:
    for tid, term, rd, key in [t for t in terms if t]:
        if len(term) >= 2 and term in txt:
            anchors.append((tid, term, slot[e], e))
print(f'\nsubstring anchors: {len(anchors)}')
for a in anchors[:40]:
    print('  ', a[0], a[1], 'slot', a[2], 'e', a[3])

def check(name, keyfn):
    asorted = sorted(anchors, key=lambda a: keyfn(a[0], a[1]))
    slots = [a[2] for a in asorted]
    viol = sum((1 for i in range(len(slots) - 1) if slots[i] > slots[i + 1]))
    print(f'{name}: violations {viol}/{len(slots) - 1}')
    if viol < 8 and len(slots) > 10:
        print('   ', [(a[1], a[2]) for a in asorted[:30]])
tmap = {t[0]: t for t in terms if t}
check('by ID', lambda tid, term: tid)
check('by term cp932', lambda tid, term: tmap[tid][1].encode('cp932'))
check('by reading', lambda tid, term: tmap[tid][2] or 'zzz')
check('by key', lambda tid, term: tmap[tid][3] or 'zzz')
check('by termlen', lambda tid, term: (len(tmap[tid][1]), tid))
