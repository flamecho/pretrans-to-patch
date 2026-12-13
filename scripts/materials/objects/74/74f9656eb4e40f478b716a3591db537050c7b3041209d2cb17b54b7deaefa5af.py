"""Annotated hex dump of a script region (SJIS-aware)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_3d3673713a'))
from cdarx import CDAR
c = CDAR(_ptp_config.value('input_7f511e733c'))
blob = c.data(2087)
A = int(sys.argv[1])
B = int(sys.argv[2])

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
i = A
while i < B:
    x = blob[i]
    if is_lead(x) and i + 1 < B:
        try:
            ch = blob[i:i + 2].decode('cp932')
            s = '%s' % ch
        except Exception:
            s = '??'
        print('%8d  %02x %02x   %s' % (i, x, blob[i + 1], s))
        i += 2
        continue
    print('%8d  %02x      <%02x>' % (i, x, x))
    i += 1
