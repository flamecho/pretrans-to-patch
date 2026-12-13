raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re
sys.path.insert(0, _ptp_config.value('input_06ac87e607'))
from cdar2 import CDAR
from h3l_extract import decode_strict, RE_JP, RE_BAD_ASCII
a = CDAR('DATA.BIN')
res = []
for i in range(a.count):
    try:
        b = a.data(i)
    except:
        continue
    n = len(b)
    cnt = 0
    chars = 0
    k = 0
    while k < n:
        if b[k] == 32 and k + 2 <= n:
            L = b[k + 1]
            if 1 <= L <= 600 and k + 2 + L <= n:
                t = decode_strict(b[k + 2:k + 2 + L])
                if t and (not RE_BAD_ASCII.search(t)) and (len(RE_JP.findall(t)) >= 2):
                    cnt += 1
                    chars += len(t)
                    k += 2 + L
                    continue
        k += 1
    if cnt > 100:
        res.append((chars, cnt, n, i))
res.sort(reverse=True)
for chars, cnt, n, i in res[:25]:
    print('idx=%-6d records=%-7d chars=%-8d len=%d' % (i, cnt, chars, n))
print('entries with >100 records:', len(res))
