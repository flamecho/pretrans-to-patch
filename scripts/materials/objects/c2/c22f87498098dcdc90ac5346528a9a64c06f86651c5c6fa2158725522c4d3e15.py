raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
runs = json.load(open(_ptp_config.value('input_abdac2fa78')))
freq = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if b[i] == 10:
            continue
        freq[b[i:i + 2]] += 1
real = {c: n for c, n in freq.items() if n >= 50}
print('real codes (freq>=50):', len(real))
codes = sorted(real)
cmap = json.load(open(_ptp_config.value('input_8e0c17cf7a')))
cell2char = {c['cell']: c['char'] for c in cmap}
dec = {}
for i, c in enumerate(codes):
    dec[c] = cell2char.get(i, '□')
import glob
files = sorted(glob.glob(_ptp_config.value('input_d4b60c3c78')))

def decode_run(b):
    out = []
    i = 0
    while i < len(b) - 1:
        if b[i] == 10:
            out.append('⏎')
            i += 1
            continue
        out.append(dec.get(b[i:i + 2], '·'))
        i += 2
    return ''.join(out)

def runs_of(fn):
    d = open(fn, 'rb').read()
    res = []
    i = 0

    def is_lead(x):
        return 129 <= x <= 159 or 224 <= x <= 239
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
            if len(buf) >= 20:
                res.append(bytes(buf))
            i = j
        else:
            i += 1
    return res
best = None
for fn in files:
    d = open(fn, 'rb').read()
    n = len(d)
    if best is None or n > best[1]:
        best = (fn, n)
print('biggest script:', best)
rs = runs_of(best[0])[:25]
for r in rs:
    print(' ', decode_run(r))
