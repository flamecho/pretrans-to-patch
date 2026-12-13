raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib, collections
import importlib.util
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_53c3c6fac9'))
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
for lab, b in E.load(_ptp_config.value('input_1786ab133d')):
    h = hashlib.md5(b).digest()
    if h in seen:
        continue
    seen.add(h)
    tagged.extend(build(b))
c = collections.Counter(tagged)
print('== 含字面「香穂子」的短消息 ==')
for k, n in c.most_common():
    kk = k.replace('\n', '')
    if kk and kk in ('香穂子', '香穂子。', '香穂子、', '香穂子？', '香穂子！'):
        print('  ', repr(kk), n)
print('== 含字面「日野」的短消息 ==')
for k, n in c.most_common():
    kk = k.replace('\n', '')
    if kk and kk in ('日野', '日野。', '日野、', '日野？', '日野！'):
        print('  ', repr(kk), n)
print('== 含字面「香穂」的短消息 ==')
for k, n in c.most_common():
    kk = k.replace('\n', '')
    if kk and kk in ('香穂', '香穂。', '香穂、', '香穂？', '香穂！'):
        print('  ', repr(kk), n)
print('== 名字槽开头的短消息(<=8) ==')
short = [(k, n) for k, n in c.items() if k.startswith(S) and len(k) <= 9]
for k, n in sorted(short, key=lambda x: -x[1])[:20]:
    print('  ', repr(k.replace('\n', '')), n)
print('== 以「。」「、」开头的短消息(<=6) ==')
for k, n in c.most_common():
    kk = k.replace('\n', '')
    if kk[:1] in ('。', '、') and len(kk) <= 6:
        print('  ', repr(kk), n)
