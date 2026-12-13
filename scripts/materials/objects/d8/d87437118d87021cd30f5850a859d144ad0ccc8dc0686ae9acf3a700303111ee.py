"""Print full raw+decoded messages for the given msgids (or list indices)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_824035dee1'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = {0, 1, 2, 3, 4, 10, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
msgs = pickle.load(open(_ptp_config.value('input_4d6abd7849'), 'rb'))
d = {}
for i, (mid, b) in enumerate(msgs):
    d.setdefault(mid, []).append((i, b))
for h in sys.argv[1:]:
    mid = int(h)
    for i, b in d.get(mid, [])[:3]:
        print('===== mid=%d idx=%d =====' % (mid, i))
        print('RAW:', ' '.join(('%02x' % z for z in b)))
        print('DEC:', E.decode(b)[0])
        print()
