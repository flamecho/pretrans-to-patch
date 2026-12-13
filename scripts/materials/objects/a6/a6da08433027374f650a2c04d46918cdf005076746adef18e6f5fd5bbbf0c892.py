"""Apply gi = code+K to real messages and print samples for several K."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {}
for p, c in pos.items():
    GP[p + 1] = c
msgs = pickle.load(open(_ptp_config.value('input_3228232f11'), 'rb'))

def toks(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                o.append(('k', b[m:m + 2].decode('cp932')))
            except Exception:
                o.append(('k', '?'))
            m += 2
            continue
        o.append(('c', x))
        m += 1
    return o

def decode(b, K, SMALL):
    out = []
    for typ, v in toks(b):
        if typ == 'k':
            out.append(v)
        else:
            gi = v + K
            out.append(GP.get(gi, '[%02x]' % v))
    return ''.join(out)
K = int(sys.argv[1]) if len(sys.argv) > 1 else 273
n = int(sys.argv[2]) if len(sys.argv) > 2 else 25
shown = 0
for mid, b in msgs:
    s = decode(b, K, None)
    if not s.strip():
        continue
    if len(s) < 4:
        continue
    print(s)
    shown += 1
    if shown >= n:
        break
