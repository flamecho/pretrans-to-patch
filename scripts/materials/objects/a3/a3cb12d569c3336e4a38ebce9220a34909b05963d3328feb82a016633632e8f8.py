raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_17467aab36'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_8dec405402'))
print('entries:', c.count)
kama = '鎌倉'.encode('cp932')
hits = []
for i in range(c.count):
    try:
        raw = c.raw(i)
    except Exception:
        continue
    if len(raw) < 16:
        continue
    try:
        if raw[0] == 120:
            data = zlib.decompress(raw)
        else:
            data = raw
    except Exception:
        continue
    cnt = data.count(kama)
    if cnt >= 2:
        hits.append((cnt, i, len(data), data[:16].hex()))
for cnt, i, sz, h in sorted(hits, reverse=True)[:15]:
    print(f'entry {i}: 鎌倉 x{cnt}, size {sz}, head {h}')
print('total hit entries:', len(hits))
