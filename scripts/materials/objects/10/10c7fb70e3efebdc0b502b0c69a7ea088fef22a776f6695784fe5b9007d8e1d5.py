"""Show full raw + decoded for given message ids (with surrounding context)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_d8348c2754'))
import emit_final as E
msgs = pickle.load(open(E.SRC, 'rb'))
lines = []
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG:
        continue
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    if hi >= 3:
        continue
    lines.append((i, mid, b, E.decode(b)[0]))
want = [int(a) for a in sys.argv[1:]]
by = {}
for i, mid, b, s in lines:
    by.setdefault(mid, []).append((i, s, b))
W = 2
for tgt in want:
    occ = by.get(tgt, [])
    if not occ:
        print('### mid=%d NOT FOUND' % tgt)
        continue
    i0 = occ[0][0]
    print('#' * 74)
    print('### mid=%d (list idx %d)' % (tgt, i0))
    for i, mid, b, s in lines:
        if i0 - W <= i <= i0 + W:
            mark = ' <<<' if mid == tgt else ''
            print('  [%5d] %s%s' % (i, s[:130], mark))
    for i, s, b in occ[:1]:
        print('  RAW: %s' % ' '.join(('%02x' % x for x in b))[:200])
