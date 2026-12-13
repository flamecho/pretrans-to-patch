"""扫描 DATA.BIN 中长度>=120 的"类文本"字节段, 标注是否属于 04 记录"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, re, sys
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_efe03fe88f'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
OUT = _ptp_config.value('input_e076cd1aa6')
BL = open(OUT, encoding='utf-8-sig').read().replace('\n', '\x00')
RUN = re.compile(b'[\\x20-\\x7e\\x81-\\x9f\\xe0-\\xfc\\n\\r\\t]{120,}')
_CTRL_OK = {9, 10, 27}

def in_rec(d, k):
    """k 是否落在某个合法 04 记录体内"""
    st = max(0, k - 8)
    for j in range(st, k + 1):
        if d[j] == 4 and j + 3 <= len(d):
            ln = struct.unpack_from('<H', d, j + 1)[0]
            e = j + 3 + ln
            if 2 <= ln <= 4000 and e <= len(d) and (d[e - 1] == 0) and (j + 3 <= k < e - 1):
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
        if jpr(t) < 0.55:
            continue
        t2 = re.sub('[\\u3000]*\\n[\\u3000]*', '', t).replace('\t', '').replace('\n', '')
        if not t2 or t2 in BL:
            continue
        cands.append((len(raw), lab, in_rec(d, k), t2[:100]))
cands.sort(reverse=True)
print('候选未回收长文本段:', len(cands))
for L, lab, ir, t in cands[:40]:
    print(f'  {L:6d} {lab:22s} in04rec={ir}  {t!r}')
