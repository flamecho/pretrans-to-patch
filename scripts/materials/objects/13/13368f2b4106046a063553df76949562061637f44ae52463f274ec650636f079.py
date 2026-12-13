raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib, collections, re
import importlib.util
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_ec74f9dd7f'))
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
for lab, b in E.load(_ptp_config.value('input_bc20a1d7b1')):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    tagged.extend(build(b))
SPLIT = re.compile('(?<=[。！？])')
sent = set()
for m in tagged:
    for s2 in SPLIT.split(m):
        if s2:
            sent.add(s2)
c = collections.Counter()
ex = []
for m in tagged:
    if S not in m:
        continue
    for s2 in SPLIT.split(m):
        if S not in s2:
            continue
        i = s2.index(S)
        pre, suf = (s2[:i], s2[i + 1:])
        for nm in ['香穂子', '日野', '香穂']:
            cand = pre + nm + suf
            if cand in sent:
                c[nm] += 1
                if len(ex) < 30:
                    ex.append((s2, nm))
print('句级同句变体命中:', dict(c))
for s2, nm in ex:
    print('   ', repr(s2), '->', nm)
