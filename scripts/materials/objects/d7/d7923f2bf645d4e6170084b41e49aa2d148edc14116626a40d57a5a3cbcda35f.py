raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, glob
cmap = json.load(open(_ptp_config.value('input_fcdc535073')))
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

def decode_with(fn, formula, n=12):

    def dec(code):
        lead, trail = code
        idx = formula(lead, trail)
        return cell2char.get(idx, '·')
    out = []
    for r in runs_of(fn)[:n]:
        s = []
        k = 0
        while k < len(r) - 1:
            if r[k] == 10:
                s.append('⏎')
                k += 1
                continue
            s.append(dec(r[k:k + 2]))
            k += 2
        out.append(''.join(s))
    return out
fn = _ptp_config.value('input_77486ef7b6')
formulas = {'row192': lambda l, t: (l - 129) * 192 + (t - 32) if 32 <= t else None, 'row224': lambda l, t: (l - 129) * 224 + (t - 32), 'row224b': lambda l, t: (l - 129) * 224 + t, 'row256': lambda l, t: (l - 129) * 256 + t, 'row192b': lambda l, t: (l - 129) * 192 + t if t >= 32 else None}
for name, f in formulas.items():
    print('=====', name)
    try:
        for line in decode_with(fn, f, 8):
            print('  ', line)
    except Exception as e:
        print('  err', e)
