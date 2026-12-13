raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_b08ccd2a60'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_c99abe1ebd'))
rows = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if len(data) < 64:
        continue
    s = data.decode('utf-16-le', errors='ignore')
    n = len(s)
    if n < 16:
        continue
    jp = sum((1 for ch in s if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿'))
    pua = sum((1 for ch in s if '\ue000' <= ch <= '\uf8ff'))
    if pua > 50 or jp > 200:
        rows.append((pua, jp, i, len(data), n, data[:12].hex()))
rows.sort(reverse=True)
print('candidates with PUA/high-JP:')
for pua, jp, i, sz, n, h in rows[:40]:
    print(f'entry {i}: size {sz} chars {n} pua {pua} jp {jp} head {h}')
