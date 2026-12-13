raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from collections import Counter
W = _ptp_config.value('input_5c17543acc')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
cnt = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cnt[c] += 1

def sjis_of(code, delta):
    v = int(code, 16) + delta
    return v
for delta in [286, 287, 288, 256, 285, 284]:
    ok = 0
    bad = 0
    sample = []
    for c in cnt:
        v = sjis_of(c, delta)
        b = bytes([v >> 8 & 255, v & 255])
        try:
            ch = b.decode('cp932')
            ok += 1
            if len(sample) < 0:
                pass
        except Exception:
            bad += 1
    print('delta %04x: ok %d bad %d' % (delta, ok, bad))
delta = 286
print('\n=== decode with delta 0x011E, top 60 by freq ===')
for c, n in cnt.most_common(60):
    v = int(c, 16) + delta
    b = bytes([v >> 8 & 255, v & 255])
    try:
        ch = b.decode('cp932')
    except Exception:
        ch = '<ERR>'
    print('%s(x%d) -> SJIS %04x = %s' % (c, n, v, ch))
