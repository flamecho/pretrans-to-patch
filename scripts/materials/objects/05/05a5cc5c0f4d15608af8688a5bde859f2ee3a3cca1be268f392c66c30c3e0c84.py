"""Find near-duplicate messages (to see whether 〓 variants exist with explicit names)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_776f611f5c'))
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
    s = E.decode(b)[0].strip()
    if s:
        lines.append((i, mid, s))
key = sys.argv[1] if len(sys.argv) > 1 else '気遣ってくれて'
print('=== messages containing %r ===' % key)
n = 0
for i, mid, s in lines:
    if key in s:
        print('  [%5d] mid=%-6d %s' % (i, mid, s[:100]))
        n += 1
print('total', n)
