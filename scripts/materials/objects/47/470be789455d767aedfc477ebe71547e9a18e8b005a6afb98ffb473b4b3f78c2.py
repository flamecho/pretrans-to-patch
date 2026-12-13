raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
d = pickle.load(open(_ptp_config.value('input_927b6b2486'), 'rb'))
t = d['t2768']
TBL = {}
for i in range(75, 161):
    TBL[i] = t[i]
msgs = pickle.load(open(_ptp_config.value('input_3bb556e4e8'), 'rb'))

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

def decode(b, C0, base=75):
    out = []
    for typ, v in toks(b):
        if typ == 'k':
            out.append(v)
        else:
            idx = base + (v - C0)
            ch = TBL.get(idx)
            out.append(ch if ch else '[%02x]' % v)
    return ''.join(out)
C0 = int(sys.argv[1], 0) if len(sys.argv) > 1 else 14
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
shown = 0
for mid, b in msgs:
    s = decode(b, C0)
    if len(s) < 6:
        continue
    print(s)
    shown += 1
    if shown >= n:
        break
