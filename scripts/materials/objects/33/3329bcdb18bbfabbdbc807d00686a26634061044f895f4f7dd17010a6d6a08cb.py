"""Clean byte-level analysis of 遥か Ultimate script messages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
from collections import Counter, defaultdict
msgs = pickle.load(open(_ptp_config.value('input_3986dd3626'), 'rb'))
NONDIALOG = {8192, 16640, 38928, 40960}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def toks(b):
    """Yield (kind, bytes) tokens: ('sjis',2bytes) or ('code',1byte)."""
    m = 0
    while m < len(b):
        x = b[m]
        if is_lead(x):
            yield ('sjis', b[m:m + 2])
            m += 2
        else:
            yield ('code', b[m:m + 1])
            m += 1

def rawhex(b):
    return ' '.join(('%02x' % x for x in b))
cnt = Counter()
for mid, b in msgs:
    if mid in NONDIALOG:
        continue
    for k, t in toks(b):
        if k == 'code':
            cnt[t[0]] += 1
print('=== single-code frequency (all) ===')
for c in sorted(cnt):
    print('  0x%02x %d' % (c, cnt[c]))
print('distinct single codes:', len(cnt))
