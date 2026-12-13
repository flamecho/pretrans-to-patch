raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
blob = open(_ptp_config.value('input_36a064248f'), 'rb').read()
n = len(blob)
CTRL = set(b'\x07v|w\x0b\x00\xff')
groups = collections.defaultdict(list)
i = 0
while i < n - 4:
    if blob[i] == 118:
        p1 = blob[i + 1]
        j = i + 3
        k = j
        out = bytearray()
        while k < n:
            x = blob[k]
            if x in CTRL:
                break
            if 129 <= x <= 159 or 224 <= x <= 239:
                if k + 1 >= n:
                    break
                out += blob[k:k + 2]
                k += 2
            else:
                out.append(x)
                k += 1
            if len(out) > 400:
                break
        if out:
            groups[p1].append(bytes(out))
        i = k if k > i else i + 1
        continue
    i += 1
main = groups[14]
print('main(0x0e) blocks', len(main), 'bytes', sum((len(b) for b in main)))
pickle.dump(main, open(_ptp_config.value('input_e89645ed06'), 'wb'), -1)
c = collections.Counter()
for b in main:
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
for v, k in c.most_common(50):
    print('  %02x %-8d %.2f%%' % (v, k, 100 * k / tot))
