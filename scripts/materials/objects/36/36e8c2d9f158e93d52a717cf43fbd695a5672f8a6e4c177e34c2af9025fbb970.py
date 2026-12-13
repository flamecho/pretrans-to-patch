raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections, re
sys.path.insert(0, _ptp_config.value('input_66f60f2e51'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b30d20d33a'))
rows = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if data[:8] != b'XF1G5200':
        continue
    s16 = data[8:].decode('utf-16-le', errors='ignore')
    pua = sum((1 for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
    kana = sum((1 for ch in s16 if '\u3040' <= ch <= 'ヿ'))
    kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
    rows.append((pua + kan, i, len(data), pua, kana, kan))
rows.sort(reverse=True)
print('XF1G total:', len(rows))
print('top 20 by text volume:')
for tv, i, sz, pua, kana, kan in rows[:20]:
    print(f'  entry {i}: {sz}B pua {pua} kana {kana} kanji {kan}')
