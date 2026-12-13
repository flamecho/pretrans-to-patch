raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_4fba5d73dc'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_6bc0c3bbcc'))
for idx in [4004, 6003]:
    try:
        raw = c.raw(idx)
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception as e:
        print(idx, 'ERR', e)
        continue
    parts = data.split(b'\x00')
    ne = sum((1 for p in parts if p))
    print(f'=== entry {idx}: {len(data)}B, null-strings {len(parts)}, non-empty {ne}')
    if ne > 50:
        shown = 0
        i = 0
        for p in parts:
            if shown >= 15:
                break
            if p:
                print(f'  seg{i}: {decode_text(p)!r}')
                shown += 1
            i += 1
