"""Show contexts of specific codes: for each occurrence, print the surrounding raw message
decoded with the em solution (so we can eyeball the intended character)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
from collections import Counter, defaultdict
a = pickle.load(open(_ptp_config.value('input_56e2f184da'), 'rb'))
msgs = pickle.load(open(_ptp_config.value('input_2ce76ad7d1'), 'rb'))
cnt = Counter()
for mid, b in msgs:
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            m += 2
            continue
        cnt[x] += 1
        m += 1
targets = [int(x, 0) for x in sys.argv[1:]]

def show(b, hi):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                out.append(b[m:m + 2].decode('cp932'))
            except Exception:
                out.append('?')
            m += 2
            continue
        if x == hi:
            out.append('【』')
        else:
            out.append(a.get(x) or '[%02x]' % x)
        m += 1
    return ''.join(out)
for hi in targets:
    print('===== code 0x%02x  count=%d  em=%s =====' % (hi, cnt[hi], a.get(hi)))
    n = 0
    for mid, b in msgs:
        m = 0
        hit = False
        while m < len(b):
            x = b[m]
            if 129 <= x <= 159 or 224 <= x <= 239:
                m += 2
                continue
            if x == hi:
                hit = True
                break
            m += 1
        if hit:
            print('  ', show(b, hi))
            n += 1
            if n >= 8:
                break
    print()
