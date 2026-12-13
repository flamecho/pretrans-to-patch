raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections, json

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239
mid = collections.Counter()
end = collections.Counter()
files = sorted(glob.glob(_ptp_config.value('input_d24e3ff414')))
msgs = []
for fn in files:
    d = open(fn, 'rb').read()
    i = 0
    n = len(d)
    while i < n - 2:
        if d[i + 1] == 254 and d[i] <= 15 and (d[i + 2] in (0, 2)):
            p = i + 3
            cur = []
            while p < n:
                b = d[p]
                if is_lead(b) and p + 1 < n:
                    cur.append(bytes([b, d[p + 1]]))
                    p += 2
                elif b == 10:
                    if p + 2 < n and d[p + 1] == 0 and (d[p + 2] == 0):
                        end['0a0000'] += 1
                        p += 3
                        break
                    mid['0a'] += 1
                    cur.append(b'\n')
                    p += 1
                else:
                    end[bytes(d[p:p + 3]).hex()] += 1
                    break
            if cur:
                msgs.append(cur)
            i = p
        else:
            i += 1
print('messages:', len(msgs))
tot = sum((len(m) for m in msgs))
print('total units:', tot)
print('mid bytes:', mid.most_common(10))
print('terminators:', end.most_common(10))
freq = collections.Counter()
for m in msgs:
    for c in m:
        if c != b'\n':
            freq[c] += 1
print('distinct codes:', len(freq), 'total chars:', sum(freq.values()))
print('top30:', [(c.hex(), n) for c, n in freq.most_common(30)])
json.dump([[c.hex() for c in m] for m in msgs], open(_ptp_config.value('input_f6d3a09641'), 'w'))
json.dump([[c.hex(), n] for c, n in freq.most_common()], open(_ptp_config.value('input_13f5bf61da'), 'w'))
