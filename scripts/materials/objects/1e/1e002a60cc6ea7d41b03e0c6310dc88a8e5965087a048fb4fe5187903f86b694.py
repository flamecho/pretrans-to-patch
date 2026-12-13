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
        continue
    key = ''
    m = re.search(b'[\\xb1-\\xdd]{2,}', rec[40:64])
    if m:
        try:
            key = m.group().decode('cp932')
        except:
            pass
    terms.append((r + 1, term, key))
tmap = {t[0]: t for t in terms}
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
certain = {}
for e, txt in descs:
    cands = [t for t in terms if len(t[1]) >= 2 and t[1] in txt]
    if len(cands) == 1:
        certain[e] = cands[0][0]
MANUAL = {305: 1, 464: 2, 37: 17, 181: 22, 92: 48, 153: 210, 157: 224, 169: 268, 33: 277, 502: 279, 274: 282, 221: 381, 137: 386}
for e, tid in MANUAL.items():
    certain[e] = tid
rows = sorted(certain.items(), key=lambda kv: slot[kv[0]])
print(f'certain pairs: {len(rows)}')
print('slot | id | term | key | firstapp_pos')
first_seen = {}
seq = []
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if len(dd) < 8 or dd[:4] in (b'GT1G', b'KTSS', b'CDAR') or dd[:2] == b'PK':
        continue
    if b'\x1e\x8b\x05$"' not in dd and b'\x1e\xcf\x02\x1e\n' not in dd:
        continue
    ins = walk_safe(dd)
    for k in range(2, len(ins)):
        off2, op2, v2, t2 = ins[k]
        if t2 is None:
            continue
        if ins[k - 1][1] == 30 and ins[k - 1][2] == 339346510 and (ins[k - 2][1] == 2):
            tid = ins[k - 2][2]
            if tid not in first_seen:
                first_seen[tid] = len(seq)
                seq.append(tid)
for e, tid in rows:
    s = slot[e]
    key = tmap.get(tid, (0, '?', '?'))[2]
    term = tmap.get(tid, (0, '?', '?'))[1]
    fp = first_seen.get(tid, -1)
    print(f'{s:4d} | {tid:4d} | {term:14s} | {key:8s} | {fp}')
