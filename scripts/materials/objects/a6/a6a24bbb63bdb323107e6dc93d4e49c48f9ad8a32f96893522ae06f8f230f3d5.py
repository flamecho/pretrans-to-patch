raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
cmap = json.load(open(_ptp_config.value('input_b80c97472c')))
cell2char = {c['cell']: c['char'] for c in cmap}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 239

def runs_of(fn, minlen=20):
    d = open(fn, 'rb').read()
    res = []
    i = 0
    while i < len(d) - 1:
        if is_lead(d[i]):
            j = i
            buf = bytearray()
            while j + 1 < len(d):
                if is_lead(d[j]):
                    buf += d[j:j + 2]
                    j += 2
                elif d[j] == 10 and j + 1 < len(d) and is_lead(d[j + 1]):
                    buf.append(10)
                    j += 1
                else:
                    break
            if len(buf) >= minlen:
                res.append(bytes(buf))
            i = j
        else:
            i += 1
    return res
fn = _ptp_config.value('input_86ea83ad35')
for base in [33024, 33056, 33057, 33088]:
    print('===== base', hex(base))
    for r in runs_of(fn)[:8]:
        s = []
        k = 0
        while k < len(r) - 1:
            if r[k] == 10:
                s.append('⏎')
                k += 1
                continue
            idx = (r[k] << 8 | r[k + 1]) - base
            s.append(cell2char.get(idx, '·') if 0 <= idx < len(cell2char) else '?')
            k += 2
        print('  ', ''.join(s))
