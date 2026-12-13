raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_6048663e78'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_97b2c61759'))
rows = []
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    try:
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if len(data) < 200:
        continue
    parts = data.split(b'\x00')
    ne = sum((1 for p in parts if p))
    if ne >= 400:
        rows.append((ne, i, len(data)))
for ne, i, sz in sorted(rows, reverse=True)[:10]:
    print(f'entry {i}: non-empty strings {ne}, size {sz}')
if rows:
    ne, i, sz = sorted(rows, reverse=True)[0]
    raw = c.raw(i)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    parts = data.split(b'\x00')
    shown = 0
    k = 0
    print(f'=== entry {i} first strings:')
    for p in parts:
        if shown >= 20:
            break
        if p:
            print(f'  seg{k}: {decode_text(p)!r}')
            shown += 1
        k += 1
