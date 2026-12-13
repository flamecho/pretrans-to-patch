raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_b6cf991d5b'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_b360231a6e'))
for idx in [1910, 3836]:
    raw = c.raw(idx)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    parts = [p for p in data.split(b'\x00') if p]
    print(f'=== entry {idx}: {len(data)}B, {len(parts)} strings')
    for j, p in enumerate(parts[:18]):
        print(f'  {j:4d}: {decode_text(p)!r}')
    kb = '京'.encode('cp932')
    idxs = [j for j, p in enumerate(parts) if p == kb]
    print('  京 exact at parts idx:', idxs[:6])
