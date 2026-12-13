raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_dc1748204b'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_524f67e558'))
k = [k.encode('cp932') for k in ['京', '京極', '怨霊', '八葉']]
rows = []
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    try:
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    cnts = [data.count(x) for x in k]
    if sum(cnts) >= 4:
        parts = data.split(b'\x00')
        ne = sum((1 for p in parts if p))
        rows.append((ne, sum(cnts), i, len(data), cnts))
rows.sort(reverse=True)
for ne, sc, i, sz, cnts in rows[:8]:
    print(f'entry {i}: strings {ne}, kw hits {cnts}, size {sz}')
