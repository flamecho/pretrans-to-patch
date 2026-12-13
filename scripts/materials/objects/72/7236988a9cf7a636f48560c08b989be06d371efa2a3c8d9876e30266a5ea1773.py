raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
runs = json.load(open(_ptp_config.value('input_c573934846')))
freq = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if b[i] == 10:
            continue
        if 129 <= b[i] <= 142:
            freq[b[i:i + 2]] += 1
print('real codes:', len(freq))
l82 = [(c[1], n) for c, n in freq.items() if c[0] == 130]
l82.sort()
print('lead 0x82 count:', len(l82))
print('trail:freq:')
line = []
for t, n in l82:
    line.append(f'{t:02x}:{n}')
print(' '.join(line))
