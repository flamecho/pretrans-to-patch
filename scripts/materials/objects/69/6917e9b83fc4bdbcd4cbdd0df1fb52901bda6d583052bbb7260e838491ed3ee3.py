raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, collections, pickle
blob = open(_ptp_config.value('input_a358826d80'), 'rb').read()
n = len(blob)
blocks = []
lens = collections.Counter()
i = 0
while i < n - 3:
    if blob[i] == 118:
        j = i + 3
        k = blob.find(b'\x07', j)
        if k < 0:
            break
        L = k - j
        if 1 <= L <= 300:
            blocks.append(blob[j:k])
            lens[L] += 1
        i = k
        continue
    i += 1
print('blocks', len(blocks), 'total bytes', sum((len(b) for b in blocks)))
print('len histogram (top 20):', lens.most_common(20))

def dist(data):
    c = collections.Counter()
    m = 0
    while m < len(data):
        b = data[m]
        if 129 <= b <= 159 or 224 <= b <= 239:
            m += 2
            continue
        c[b] += 1
        m += 1
    return c
c = dist(b''.join(blocks))
tot = sum(c.values())
print('single bytes in blocks', tot, 'types', len(c))
print('--- top 40')
for v, k in c.most_common(40):
    print('  %02x %-8d %.2f%%' % (v, k, 100 * k / tot))
pickle.dump(blocks, open(_ptp_config.value('input_e31c4b01bb'), 'wb'), -1)
