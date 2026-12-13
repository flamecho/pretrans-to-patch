"""Dump the opening dialogue with raw bytes so we can align against the known-correct
Japanese (provided by the user) and recover the punctuation codes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_3e1ea065c9'))
import emit_v5 as E
msgs = pickle.load(open(E.SRC, 'rb'))

def garbage(b):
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
    return hi >= 3
rows = []
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    s = E.decode(b)[0].strip()
    if not s:
        continue
    rows.append((i, mid, b, s))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 44
for i, mid, b, s in rows[:N]:
    print('[%5d] mid=%-6d %s' % (i, mid, s))
    print('       %s' % b.hex())
