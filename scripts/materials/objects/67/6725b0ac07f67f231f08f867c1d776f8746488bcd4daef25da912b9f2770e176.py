raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_7156c6f165'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_a51d25b4a7'))

def hexdump(b, n=128):
    for i in range(0, min(n, len(b)), 16):
        chunk = b[i:i + 16]
        hx = ' '.join(('%02x' % x for x in chunk))
        asc = ''.join((chr(x) if 32 <= x < 127 else '.' for x in chunk))
        print('%04x  %-47s  %s' % (i, hx, asc))
for eid in [40, 25, 481, 94]:
    d = cd.data(eid)
    print('\n===== entry %d  size=%d =====' % (eid, len(d)))
    print('first4 =', d[:4].hex(), d[:4])
    hexdump(d, 96)
