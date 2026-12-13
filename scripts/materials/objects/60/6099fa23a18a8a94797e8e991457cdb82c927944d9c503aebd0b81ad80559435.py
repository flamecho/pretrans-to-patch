"""盲区排查: 不在 04 记录内、长度>=24 字节的日文串 (可能是另一种文本存储)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, re
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_8fe13ad8ae'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
OUT = _ptp_config.value('input_3a0ba4b545')
BL = open(OUT, encoding='utf-8-sig').read()
_norm = lambda s: re.sub('[\\s\\u3000]+', '', s)
BIG = '\x00'.join((_norm(l) for l in BL.splitlines()))
RUN = re.compile(b'[\\x20-\\x7e\\x81-\\x9f\\xe0-\\xfc]{24,}')

def covered_by_rec(d, k, L):
    """[k,k+L) 是否落在某个合法 04 记录体内"""
    st = max(0, k - 8)
    for j in range(st, k + 1):
        if d[j] == 4:
            ln = struct.unpack_from('<H', d, j + 1)[0]
            e = j + 3 + ln
            if 2 <= ln <= 4000 and e <= len(d) and (d[e - 1] == 0) and (j + 3 <= k) and (k < e - 1):
                return True
    return False

def jpr(t):
    if not t:
        return 0
    return sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿')) / len(t)
cands = []
for lab, d in g.gen(open(g.PATH, 'rb').read(), 'root'):
    for m in RUN.finditer(d):
        k = m.start()
        raw = m.group()
        try:
            t = raw.decode('cp932')
        except Exception:
            continue
        if jpr(t) < 0.6:
            continue
        if covered_by_rec(d, k, len(raw)):
            continue
        n = _norm(t)
        if not n or n in BIG:
            continue
        if sum((1 for c in t if '\u3040' <= c <= 'ゟ')) < 3:
            continue
        cands.append((len(raw), lab, t[:110]))
cands.sort(reverse=True)
print('非记录内日文串候选:', len(cands))
for L, lab, t in cands[:40]:
    print(f'  {L:5d} {lab:22s} {t!r}')
