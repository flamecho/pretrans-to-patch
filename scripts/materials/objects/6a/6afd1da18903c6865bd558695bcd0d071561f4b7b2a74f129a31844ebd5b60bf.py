raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_9e3c8451a4'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_d6624486bc'))
print('entries:', c.count)
keys = [k.encode('cp932') for k in ['怨霊', '八葉', '神子', '京']]
cands = []
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    try:
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    cnts = [data.count(k) for k in keys]
    if min(cnts) >= 2:
        cands.append((sum(cnts), i, len(data)))
for s, i, sz in sorted(cands, reverse=True)[:10]:
    print(f'entry {i}: score {s}, size {sz}')
