raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib, collections
import importlib.util
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_8cec488353'))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
S = chr(1)
NAME = bytes([30, 207, 2, 30, 10, 30, 231, 7, 144, 50])
seen = set()
msgs = []
for lab, b in E.load(_ptp_config.value('input_c5d2a0b953')):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    m, u, ng = E.process(b)
    msgs.extend(m)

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
for lab, b in E.load(_ptp_config.value('input_c5d2a0b953')):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    tagged.extend(build(b))
mset = set(tagged)
withname = [m for m in tagged if S in m]
print('msgs', len(tagged), 'with name slot', len(withname))
c = collections.Counter()
ex = []
for m in withname:
    i = m.index(S)
    pre, suf = (m[:i], m[i + 1:])
    if S in suf:
        continue
    hit = [nm for nm in ['香穂子', '日野', '香穂', 'かほこ', 'ひの'] if pre + nm + suf in mset]
    if hit:
        c.update(hit)
        if len(ex) < 25:
            ex.append((m.replace('\n', '⏎'), hit))
print('exact FULL-message twin:', dict(c))
for m, h in ex[:25]:
    print('   ', repr(m), h)
