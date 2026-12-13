raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_b35494b75e'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_3e77272bb1'))
print('entries:', c.count)
k1 = '春日先輩'.encode('cp932')
k2 = '望美'.encode('cp932')
hits = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    c1 = data.count(k1)
    c2 = data.count(k2)
    if c1 >= 1:
        hits.append((i, len(data), c1, c2))
for i, sz, a, b in hits[:20]:
    print(f'entry {i}: size {sz}, 春日先輩 x{a}, 望美 x{b}')
