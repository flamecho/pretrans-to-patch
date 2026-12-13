raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_63909f772e'), 'rb').read()
print('size', len(d))
import struct
ops = {}
i = 0
n = 0
while n < 5:
    i = d.find(b'\x0c\xfe\x00', i)
    if i < 0:
        break
    lo = max(0, i - 30)
    hi = min(len(d), i + 120)
    seg = d[lo:hi]
    print(f'=== 0cfe00 @{i:#x}')
    p = i + 3
    out = []
    for _ in range(12):
        b = d[p]
        if b == 10:
            out.append('0a')
            p += 1
            continue
        if (129 <= b <= 159 or 224 <= b <= 239) and p + 1 < len(d):
            out.append(f'{b:02x}{d[p + 1]:02x}')
            p += 2
            continue
        out.append(f'{b:02x}')
        p += 1
    print(' ', ' '.join(out))
    n += 1
    i += 1
import collections
c = collections.Counter()
i = 0
while i < len(d) - 3:
    if d[i] == 12 and d[i + 1] == 254:
        c['0cfe'] += 1
        i += 1
        continue
    i += 1
print('0cfe count:', c['0cfe'])
