"""Dump an annotated hex region of a CDAR entry."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_df6c932c5a'))
from cdar2 import CDAR
idx = int(sys.argv[1])
start = int(sys.argv[2], 0)
length = int(sys.argv[3], 0) if len(sys.argv) > 3 else 512
HW = '。「」、・ヲァィゥェォャュョッーアイウエオカキクケソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜'
HW = '。「」、・ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜'
a = CDAR('DATA.BIN')
blob = a.data(idx)
print('idx=%d len=%d' % (idx, len(blob)))
i = start
end = min(len(blob), start + length)
while i < end:
    b = blob[i]
    tag = ''
    if b == 32 and i + 2 <= len(blob):
        L = blob[i + 1]
        seg = blob[i + 2:i + 2 + L]
        tag = 'TXT(%d) %s' % (L, seg[:40].hex(' '))
    elif b == 93:
        tag = '5d %02x %02x' % (blob[i + 1], blob[i + 2]) if i + 2 < len(blob) else '5d'
    elif b == 71:
        tag = '47 %02x %02x' % (blob[i + 1], blob[i + 2]) if i + 2 < len(blob) else '47'
    elif b == 91:
        tag = '5b %02x %02x' % (blob[i + 1], blob[i + 2]) if i + 2 < len(blob) else '5b'
    elif b == 37:
        tag = '25 %02x %02x' % (blob[i + 1], blob[i + 2]) if i + 2 < len(blob) else '25'
    print('%08x %02x %s' % (i, b, tag))
    i += 1
