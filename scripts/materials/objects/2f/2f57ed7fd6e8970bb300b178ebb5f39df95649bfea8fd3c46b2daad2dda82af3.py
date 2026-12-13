"""Annotated byte-level dump of a region of CDAR entry 2087."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_8f416bdd3c'))
sys.path.insert(0, _ptp_config.value('input_f1e96b9d87'))
from cdarx import CDAR
import emit_v5 as E
c = CDAR(_ptp_config.value('input_814c6a55fe'))
blob = c.data(2087)
a = int(sys.argv[1])
b = int(sys.argv[2])
j = a
while j < b:
    x = blob[j]
    if x == 124 and j + 2 < b:
        print('%-8d 7c %02x %02x        [MSGID %d]' % (j, blob[j + 1], blob[j + 2], blob[j + 1] | blob[j + 2] << 8))
        j += 3
    elif x == 118:
        print('%-8d 76 %02x %02x        [SEG]' % (j, blob[j + 1], blob[j + 2]))
        j += 3
    elif x == 119:
        print('%-8d 77 %02x %02x        [GRP %d]' % (j, blob[j + 1], blob[j + 2], blob[j + 1] | blob[j + 2] << 8))
        j += 3
    elif x == 7:
        print('%-8d 07 %-12s 。' % (j, ''))
        j += 1
    elif x == 10:
        print('%-8d 0a %-12s <BR>' % (j, ''))
        j += 1
    elif E.is_lead(x) and j + 1 < len(blob):
        try:
            print('%-8d %02x %02x          %s' % (j, x, blob[j + 1], blob[j:j + 2].decode('cp932')))
            j += 2
        except Exception:
            print('%-8d %02x ??          <INVALID LEAD>' % (j, x))
            j += 1
    else:
        ch = E.TABLE.get(x) or E.SPECIAL.get(x) or E.MACRO.get(x) or E.NAMEFORM.get(x)
        print('%-8d %02x %-12s %s' % (j, x, '', ch if ch else '[%02x]' % x))
        j += 1
