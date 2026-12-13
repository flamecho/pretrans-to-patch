raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_c74d1af192'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_0aa19e351b'))
kws = {'八葉': bytes.fromhex('94aa9774'), '千尋': bytes.fromhex('90e79071'), '葦原': bytes.fromhex('88af8cb4')}
hits = {k: [] for k in kws}
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0 or s > 800000:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    data = None
    if len(blob) >= 2 and blob[0] == 120:
        try:
            data = zlib.decompress(blob)
        except Exception:
            data = blob
    else:
        data = blob
    for k, kb in kws.items():
        if kb in data:
            hits[k].append((i, len(data)))
for k, v in hits.items():
    print(k, len(v), v[:40])
