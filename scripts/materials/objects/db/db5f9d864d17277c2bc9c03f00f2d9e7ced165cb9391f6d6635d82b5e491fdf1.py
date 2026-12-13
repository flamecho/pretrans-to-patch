raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_c7b2dcf4e7'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b7064f618c'))
p = 'ありがとう'.encode('cp932')
sw = b''
for k in range(0, len(p), 2):
    sw += bytes([p[k + 1], p[k]])
print('swapped arigato:', sw.hex())
hits = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    n1 = data.count(sw)
    if n1 >= 2:
        hits.append((i, len(data), n1))
print('byte-swapped hits:', len(hits), hits[:10])
