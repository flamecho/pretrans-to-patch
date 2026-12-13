raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_66c97b1e30'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_afe6718bb2'))
raw = c.raw(4418)
data = zlib.decompress(raw) if raw[0] == 120 else raw
parts = [p for p in data.split(b'\x00') if p]
print('non-empty:', len(parts))
names = ['京', '吉野', '熊野', '鎌倉', '嚴神社', '鬼斬丸', '秘密の結社', '士', '陰陽師', '怨霊', '八葉', '神子', '龍神']
for n in names:
    kb = n.encode('cp932')
    idxs = [j for j, p in enumerate(parts) if p == kb]
    if idxs:
        print(f'{n}: parts idx {idxs[:5]} (of {len(parts)})')
print('--- first 25 strings ---')
for j, p in enumerate(parts[:25]):
    print(f'{j:4d}: {decode_text(p)!r}')
