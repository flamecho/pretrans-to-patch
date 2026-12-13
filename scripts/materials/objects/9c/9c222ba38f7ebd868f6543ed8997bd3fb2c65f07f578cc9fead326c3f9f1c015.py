"""反向核查 v2: 归一化去空白, 排除内部标签, 找出真正未进成品的正文"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, re
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_91b80f523f'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
OUT = _ptp_config.value('input_e3b95d2540')
BL = open(OUT, encoding='utf-8-sig').read()
_norm = lambda s: re.sub('[\\s\\u3000]+', '', s)
BIG = '\x00'.join((_norm(l) for l in BL.splitlines()))
_CTRL_OK = {9, 10, 27}
NOISE = [re.compile('^イベント・'), re.compile('^回想録[0-9０-９]+$'), re.compile('^配信イベント[0-9０-９]*$'), re.compile('^札[0-9０-９]+$'), re.compile('^(ダミー|仮|予備|テスト)$'), re.compile('^バグ発生'), re.compile('フラグ$')]

def decode_rec(body):
    out = []
    i, n = (0, len(body))
    while i < n:
        c = body[i]
        if c == 27:
            i += 2
            continue
        if c < 32:
            out.append(chr(c))
            i += 1
            continue
        if 129 <= c <= 159 or 224 <= c <= 252:
            out.append(body[i:i + 2].decode('cp932', errors='replace'))
            i += 2
        else:
            out.append(chr(c))
            i += 1
    return ''.join(out)

def recs(d):
    i, n = (0, len(d))
    while True:
        i = d.find(b'\x04', i)
        if i < 0 or i >= n - 3:
            break
        ln = struct.unpack_from('<H', d, i + 1)[0]
        if 2 <= ln <= 4000 and i + 3 + ln <= n and (d[i + 3 + ln - 1] == 0):
            body = d[i + 3:i + 3 + ln - 1]
            if b'\x00' not in body and all((x >= 32 or x in _CTRL_OK for x in body)):
                yield body
            i = i + 3 + ln
            continue
        i += 1

def jp(t):
    return sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))

def is_noise(t):
    return any((r.search(t) for r in NOISE))
missing = []
for lab, d in g.gen(open(g.PATH, 'rb').read(), 'root'):
    ok = 0
    bad = []
    badjp = 0
    for body in recs(d):
        t = decode_rec(body)
        if jp(t) < 6:
            continue
        n = _norm(t)
        if not n:
            continue
        if n in BIG:
            ok += 1
        elif not is_noise(t):
            bad.append(t[:80])
            badjp += jp(t)
    if bad and badjp >= 80:
        missing.append((badjp, lab, len(bad), ok, bad[:4]))
missing.sort(reverse=True)
print('真正未入库的正文条目:', len(missing))
for tot, lab, nb, ok, ex in missing[:30]:
    print(f'  {lab:22s} 缺失jp={tot:6d} 缺记录={nb} 命中={ok}')
    for e in ex:
        print('       ', repr(e))
