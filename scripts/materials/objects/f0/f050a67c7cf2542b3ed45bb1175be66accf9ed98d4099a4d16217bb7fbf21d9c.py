raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239
pre = collections.Counter()
files = sorted(glob.glob(_ptp_config.value('input_4f1729f32e')))
tot = 0
for fn in files:
    d = open(fn, 'rb').read()
    i = 0
    n = len(d)
    while i < n - 1:
        if is_lead(d[i]):
            j = i
            m = 0
            while j + 1 < n and is_lead(d[j]):
                j += 2
                m += 1
                if j < n and d[j] == 10:
                    j += 1
            if m >= 4:
                tot += 1
                pre[bytes(d[max(0, i - 3):i])] += 1
            i = j
        else:
            i += 1
print('runs:', tot, 'total text bytes:', sum((len(k) * v for k, v in pre.items())))
for k, v in pre.most_common(25):
    print(f'{k.hex()}: {v}')
