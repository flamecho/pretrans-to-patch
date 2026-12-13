raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, collections, pickle, re
blob = open(_ptp_config.value('input_882dab5fbc'), 'rb').read()
n = len(blob)
STOP = set(b'\x07v|w\x0b\x00\xff')
blocks = []
i = 0
while i < n - 4:
    if blob[i] == 118:
        j = i + 3
        k = j
        while k < n and blob[k] not in STOP:
            if 129 <= blob[k] <= 159 or 224 <= blob[k] <= 239:
                k += 2
            else:
                k += 1
        L = k - j
        if 1 <= L <= 300:
            blocks.append(blob[j:k])
        i = k
        continue
    i += 1
print('blocks', len(blocks), 'bytes', sum((len(b) for b in blocks)))
c = collections.Counter()
for b in blocks:
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            m += 2
            continue
        c[x] += 1
        m += 1
tot = sum(c.values())
print('single', tot, 'types', len(c))
for v, k in c.most_common(45):
    print('  %02x %-8d %.2f%%' % (v, k, 100 * k / tot))
pickle.dump(blocks, open(_ptp_config.value('input_aa51a1b304'), 'wb'), -1)
