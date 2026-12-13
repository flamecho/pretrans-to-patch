raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, json, collections

def extract(path):
    d = open(path, 'rb').read()
    msgs = []
    cur = []
    i = 0
    n = len(d)
    while i < n - 2:
        if d[i] == 12 and d[i + 1] == 254 and (d[i + 2] == 0):
            p = i + 3
            while p + 1 < n:
                if d[p] == 10:
                    if p + 2 < n and d[p + 1] == 0 and (d[p + 2] == 0):
                        p += 3
                        break
                    p += 1
                    continue
                b = d[p]
                if 129 <= b <= 159 or 224 <= b <= 239:
                    cur.append(bytes([b, d[p + 1]]))
                    p += 2
                else:
                    break
            if cur:
                msgs.append(cur)
                cur = []
            i = p
        else:
            i += 1
    return msgs
all_msgs = []
files = sorted(glob.glob(_ptp_config.value('input_b448dc3cbd')))
for f in files:
    all_msgs.extend(extract(f))
print('messages:', len(all_msgs))
freq = collections.Counter()
tot = 0
for m in all_msgs:
    for c in m:
        freq[c] += 1
        tot += 1
print('total chars:', tot, 'distinct:', len(freq))
top = freq.most_common(40)
print('top40:', [(c.hex(), n) for c, n in top])
json.dump([[c.hex(), n] for c, n in freq.most_common()], open(_ptp_config.value('input_dc4e1f28b1'), 'w'))
with open(_ptp_config.value('input_498b736169'), 'w') as f:
    json.dump([[c.hex() for c in m] for m in all_msgs], f)
