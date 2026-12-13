"""Show the 7c candidates rejected by the v9 rule, so we can confirm no real message is lost."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_a0ce350b1b'))
sys.path.insert(0, _ptp_config.value('input_d4538afce2'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_d641711a86'))
blob = c.data(2087)
n = len(blob)
GAP = 64
LIM = int(sys.argv[1]) if len(sys.argv) > 1 else 30

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
i = 0
last = -1
shown = 0
total = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124 and i + 3 < n:
        msgid = blob[i + 1] | blob[i + 2] << 8
        if blob[i + 3] == 118 or last < msgid <= last + GAP:
            last = msgid
            i += 1
            continue
        total += 1
        if shown < LIM:
            seg = blob[max(0, i - 12):i + 30]
            print('@%-8d msgid=%-6d(last=%d)  RAW: %s' % (i, msgid, last, ' '.join(('%02x' % z for z in seg))))
            print('               DEC: %s' % E.decode(seg)[0][:56])
            shown += 1
        i += 1
        continue
    if x in (118, 126, 121, 119):
        i += 3
        continue
    i += 1
print('total rejected:', total)
