raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, json

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def extract_runs(d):
    """maximal runs of (lead,trail) pairs, allowing 0x0a between pairs"""
    runs = []
    i = 0
    n = len(d)
    while i < n - 1:
        if is_lead(d[i]):
            j = i
            buf = bytearray()
            while j + 1 < n:
                if is_lead(d[j]):
                    buf += d[j:j + 2]
                    j += 2
                elif d[j] == 10 and j + 1 < n and is_lead(d[j + 1]):
                    buf.append(10)
                    j += 1
                else:
                    break
            if len(buf) >= 8:
                runs.append((i, bytes(buf)))
            i = j
        else:
            i += 1
    return runs
allruns = []
for fn in sorted(glob.glob(_ptp_config.value('input_677625da63'))):
    d = open(fn, 'rb').read()
    for off, r in extract_runs(d):
        allruns.append({'f': fn.split('\\')[-1], 'o': off, 'b': r.hex()})
json.dump(allruns, open(_ptp_config.value('input_9fe3578c0e'), 'w'))
import collections
freq = collections.Counter()
codes = set()
for r in allruns:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b), 2):
        if b[i] == 10:
            continue
        codes.add(b[i:i + 2])
        freq[b[i:i + 2]] += 1
print('runs:', len(allruns))
print('total text bytes:', sum((len(bytes.fromhex(r['b'])) for r in allruns)))
print('distinct codes:', len(codes))
sc = sorted(codes)
print('code range:', sc[0].hex(), '-', sc[-1].hex())
leads = collections.Counter((c[0] for c in codes))
print('lead dist:', {hex(k): v for k, v in sorted(leads.items())})
print('top20:', [(c.hex(), n) for c, n in freq.most_common(20)])
json.dump([[c.hex(), n] for c, n in freq.most_common()], open(_ptp_config.value('input_8171c467e4'), 'w'))
