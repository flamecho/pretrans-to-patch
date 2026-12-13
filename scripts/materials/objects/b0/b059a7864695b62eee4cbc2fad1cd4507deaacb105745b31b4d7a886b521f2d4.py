raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib, collections, probe_c3 as p, corda_3_extract as E
BOUND, CLOSE, C7, M91 = (E.BOUND, E.CLOSE, E.C7, E.M91)
NAME = bytes([30, 207, 2, 30, 10, 30, 231, 7, 144, 50])
S = chr(1)

def build(b):
    recs = E.find_records(b)
    out, cur = ([], [])
    for i, (s, e, t) in enumerate(recs):
        gap = b[recs[i - 1][1]:s] if i > 0 else b[:s]
        sep = BOUND in gap or CLOSE + C7 in gap or M91 in gap or (C7 in gap)
        if i > 0 and (not gap.startswith(CLOSE)) and (b[recs[i - 1][1]:recs[i - 1][1] + 5] != CLOSE):
            sep = True
        if sep and cur:
            out.append(''.join(cur))
            cur = []
        if NAME in gap:
            cur.append(S)
        cur.append(t)
        nxt = recs[i + 1][0] if i + 1 < len(recs) else len(b)
        if not b[e:nxt].startswith(CLOSE):
            out.append(''.join(cur))
            cur = []
    if cur:
        out.append(''.join(cur))
    return out
seen = set()
msgs = []
for lab, b in p.load('dec/DATA.BIN'):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    msgs += build(b)
withname = [m for m in msgs if S in m]
msset = set(msgs)
print('msgs total', len(msgs), 'with name slot', len(withname))
c = collections.Counter()
ex = []
for m in withname:
    i = m.index(S)
    pre, suf = (m[:i], m[i + 1:])
    if S in suf:
        continue
    hit = [nm for nm in ['小日向', 'かなで', 'ひな'] if pre + nm + suf in msset]
    if hit:
        c.update(hit)
        if len(ex) < 40:
            ex.append((m, hit))
print('exact FULL-message twin:', dict(c))
for m, h in ex[:40]:
    print('   ', repr(m), h)
