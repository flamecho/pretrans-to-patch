"""Search the decoded corpus for a substring and dump the raw bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_a34cbf6779'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
LIM = int(sys.argv[2]) if len(sys.argv) > 2 else 8
needle = sys.argv[1]
n = 0
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    s = E.decode(b)[0]
    if needle in s:
        print('mid=%-6d  %s' % (mid, s[:90]))
        print('   RAW: %s' % ' '.join(('%02x' % z for z in b)))
        n += 1
        if n >= LIM:
            break
print('hits:', n)
