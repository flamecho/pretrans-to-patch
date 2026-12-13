raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib, collections
import importlib.util
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_9a580b4e4b'))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
S = chr(1)
NAME = bytes([30, 207, 2, 30, 10, 30, 231, 7, 144, 50])

def build(b):
    recs = E.find_records(b)
    out, cur = ([], [])
    for i, (s, e, t) in enumerate(recs):
        gap = b[recs[i - 1][1]:s] if i > 0 else b[:s]
        sep = E.BOUND in gap or E.C7 + E.CLOSE in gap or E.M91 in gap or (E.C7 in gap)
        if i > 0 and (not gap.startswith(E.CLOSE)) and (b[recs[i - 1][1]:recs[i - 1][1] + 5] != E.CLOSE):
            sep = True
        if sep and cur:
            out.append(''.join(cur))
            cur = []
        if NAME in gap:
            cur.append(S)
        cur.append(t)
        nxt = recs[i + 1][0] if i + 1 < len(recs) else len(b)
        if not (b[e:nxt].startswith(E.CLOSE) or b[e:nxt].startswith(E.INS)):
            out.append(''.join(cur))
            cur = []
    if cur:
        out.append(''.join(cur))
    return out
seen = set()
tagged = []
for lab, b in E.load(_ptp_config.value('input_6cd92631fb')):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    tagged.extend(build(b))
mset = set(tagged)
c = collections.Counter()
ex = []
for m in tagged:
    if len(m) > 40:
        continue
    for nm in ['香穂子', '日野', '香穂']:
        if nm == S or nm not in m:
            continue
        cand = m.replace(nm, S)
        if cand != m and cand in mset:
            c[nm] += 1
            if len(ex) < 30:
                ex.append((m.replace('\n', '⏎'), nm, cand.replace('\n', '⏎')))
print('反向命中:', dict(c))
for a, nm, b2 in ex:
    print('   ', repr(a), '->', nm, '=>', repr(b2))
