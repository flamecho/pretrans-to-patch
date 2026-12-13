"""Inspect every `7c <u16>` candidate that is NOT followed by 0x76."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_114876117a'))
sys.path.insert(0, _ptp_config.value('input_35e2e9b4e1'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_8987128cdb'))
blob = c.data(2087)
n = len(blob)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
LIM = int(sys.argv[1]) if len(sys.argv) > 1 else 30
shown = 0
total = 0
with76 = 0
i = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 124 and i + 3 < n:
        total += 1
        if blob[i + 3] == 118:
            with76 += 1
        elif shown < LIM:
            mid = blob[i + 1] | blob[i + 2] << 8
            seg = blob[max(0, i - 10):i + 26]
            print('@%-8d msgid=%-6d RAW: %s' % (i, mid, ' '.join(('%02x' % z for z in seg))))
            print('            DEC: %s' % E.decode(seg)[0][:60])
            shown += 1
        i += 1
        continue
    i += 1
print()
print('7c candidates: %d   with 76: %d   without: %d' % (total, with76, total - with76))
