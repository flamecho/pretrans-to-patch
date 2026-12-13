"""Show raw bytes for output lines whose bracket usage looks odd."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_02142bc6c0'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
TARGETS = set((int(x) for x in sys.argv[1:]))

def garbage(b):
    m = 0
    hi = 0
    while m < len(b):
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
    return hi >= 2
lines = []
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG or garbage(b):
        continue
    s = E.decode(b)[0].strip()
    if s:
        lines.append((i, mid, b, s))
for n in TARGETS:
    i, mid, b, s = lines[n - 1]
    print('line %d  msgidx=%d mid=%d' % (n, i, mid))
    print('  TXT: %s' % s)
    print('  RAW: %s' % ' '.join(('%02x' % z for z in b)))
    print('  ctx:')
    for k in range(max(0, n - 1 - 3), min(len(lines), n - 1 + 4)):
        mark = '>>' if k == n - 1 else '  '
        print('    %s %6d %s' % (mark, k + 1, lines[k][3][:70]))
    print()
