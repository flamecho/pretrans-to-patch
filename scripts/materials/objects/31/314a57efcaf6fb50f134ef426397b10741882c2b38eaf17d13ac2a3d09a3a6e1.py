raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
msgs = pickle.load(open(_ptp_config.value('input_e9467ead4a'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_6c21a93b3e'), 'rb'))['mapping']

def toks(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                o.append(b[m:m + 2].decode('cp932'))
            except Exception:
                o.append('?')
            m += 2
            continue
        o.append(x)
        m += 1
    return o

def show(b):
    parts = []
    for t in toks(b):
        if isinstance(t, int):
            parts.append('%s<%02x>' % (mp.get(t, '?'), t))
        else:
            parts.append(t)
    return ''.join(parts)
key = sys.argv[1] if len(sys.argv) > 1 else None
n = 0
for mid, b in msgs:
    s = ''.join((t if isinstance(t, str) else mp.get(t, '[%02x]' % t) for t in toks(b)))
    if key and key not in s:
        continue
    print(show(b))
    n += 1
    if n >= int(sys.argv[2]) if len(sys.argv) > 2 else n >= 30:
        break
