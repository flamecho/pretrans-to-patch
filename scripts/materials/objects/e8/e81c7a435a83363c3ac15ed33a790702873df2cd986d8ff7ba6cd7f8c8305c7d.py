"""For every message whose raw bytes end with 7e <idx>, look up that spot in the
script blob and show what actually follows."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_ff8811366b'))
sys.path.insert(0, _ptp_config.value('input_b91921093a'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_88695c75f0'))
blob = c.data(2087)
msgs = pickle.load(open(E.SRC, 'rb'))
shown = 0
for mid, b in msgs:
    if mid in E.NONDIALOG or len(b) < 3:
        continue
    if b[-2] != 126:
        continue
    idx = b[-1]
    j = blob.find(b[-8:])
    if j < 0:
        print('mid=%-6d tail=%s  (blob lookup failed)' % (mid, b[-8:].hex()))
        continue
    tail = blob[j:j + 14]
    print('mid=%-6d idx=0x%02X  blob: %s' % (mid, idx, ' '.join(('%02x' % z for z in tail))))
    shown += 1
    if shown >= 22:
        break
print('shown', shown)
