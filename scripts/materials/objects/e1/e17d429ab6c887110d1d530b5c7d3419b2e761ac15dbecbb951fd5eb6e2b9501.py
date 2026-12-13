raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_6a8856a6c3'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_7209018c67'))
pats = {'arigatou_utf16': 'ありがとう'.encode('utf-16-le'), 'sumimasen_utf16': 'すみません'.encode('utf-16-le'), 'arigatou_sjis': 'ありがとう'.encode('cp932'), 'desu_utf16': 'です'.encode('utf-16-le')}
hits = {k: [] for k in pats}
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    for k, p in pats.items():
        n = data.count(p)
        if n >= 2:
            hits[k].append((i, len(data), n))
for k, v in hits.items():
    print(k, len(v), v[:8])
