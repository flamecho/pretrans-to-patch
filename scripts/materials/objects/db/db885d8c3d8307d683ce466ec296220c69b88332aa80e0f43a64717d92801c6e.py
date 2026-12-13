"""Find messages whose decoded text contains a given Japanese substring, and dump raw."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_a8a4fa1051'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
KEYS = sys.argv[1:]
for key in KEYS:
    print('================== %s ==================' % key)
    n = 0
    for i, (mid, b) in enumerate(msgs):
        if mid in E.NONDIALOG:
            continue
        s, unk = E.decode(b)
        if key in s:
            print('  idx=%-6d mid=%-6d %s' % (i, mid, s.strip()[:90]))
            print('     RAW: %s' % ' '.join(('%02x' % z for z in b)))
            n += 1
            if n >= 6:
                break
    if n == 0:
        print('  (not found)')
    print()
