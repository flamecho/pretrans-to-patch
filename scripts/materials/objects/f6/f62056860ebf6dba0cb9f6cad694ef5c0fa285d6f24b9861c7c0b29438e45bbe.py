"""Tune the garbage-message filter: count bytes >= 0xA0 AFTER skipping SJIS pairs
and 7e escapes, then see how many messages each threshold removes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_ea8ceb7283'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))

def classify(b):
    m = 0
    hi = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    return hi
for th in (1, 2, 3, 4):
    k = sum((1 for mid, b in msgs if mid not in E.NONDIALOG and classify(b) >= th))
    print('threshold >=%d : %d messages dropped' % (th, k))
print()
print('--- threshold>=2 时会被丢、但 threshold>=3 时保留的消息（抽查）---')
n = 0
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    c = classify(b)
    if c == 2:
        s = E.decode(b)[0].strip()
        if s:
            print('  mid=%-6d %s' % (mid, s[:70]))
            print('              RAW: %s' % ' '.join(('%02x' % z for z in b[:40])))
            n += 1
            if n >= 12:
                break
