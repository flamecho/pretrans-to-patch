"""Locate a byte pattern inside CDAR entry 2087 and dump the surrounding raw context."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_b276e43cff'))
sys.path.insert(0, _ptp_config.value('input_fc4abd2582'))
from cdarx import CDAR
import emit_v5 as E
c = CDAR(_ptp_config.value('input_cff98a2f33'))
blob = c.data(2087)
pats = sys.argv[1:]
for h in pats:
    p = bytes.fromhex(h)
    print('================ %s ================' % h)
    i = 0
    n = 0
    while n < 3:
        j = blob.find(p, i)
        if j < 0:
            break
        a = max(0, j - 40)
        b = min(len(blob), j + len(p) + 40)
        seg = blob[a:b]
        print('@%d  RAW: %s' % (j, ' '.join(('%02x' % z for z in seg))))
        print('     DEC: %s' % E.decode(seg)[0])
        i = j + 1
        n += 1
    print()
