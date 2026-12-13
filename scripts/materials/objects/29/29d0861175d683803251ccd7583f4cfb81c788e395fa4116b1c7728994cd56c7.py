raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_3f432dd621'))
from cdar import CDAR
from haruka_extract import decode_text
c = CDAR(_ptp_config.value('input_bbc2c12ef5'))
names = ['京', '吉野', '熊野', '鎌倉', '嚴神社', '鬼斬丸', '秘密の結社', '士', '陰陽師', '怨霊', '八葉', '神子', '龍神']
keys = {n: n.encode('cp932') for n in names}
rows = []
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    try:
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if len(data) < 300:
        continue
    parts = set(data.split(b'\x00'))
    hits = sum((1 for n in names if keys[n] in parts))
    if hits >= 3:
        rows.append((hits, i, len(data), sum((1 for p in parts if p))))
for h, i, sz, ne in sorted(rows, reverse=True)[:8]:
    print(f'entry {i}: exact-segment hits {h}/13, size {sz}, strings {ne}')
