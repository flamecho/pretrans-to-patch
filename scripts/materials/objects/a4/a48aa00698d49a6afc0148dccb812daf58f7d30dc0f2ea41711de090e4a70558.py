raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_10681bb94d'))
from cdar import CDAR
sc = CDAR(_ptp_config.value('input_356187b71d'))
rows = []
zero = 0
for i in range(sc.count):
    try:
        b = sc.data(i)
    except Exception:
        zero += 1
        continue
    if len(b) < 64:
        zero += 1
        continue
    s = b.decode('utf-16-le', errors='ignore')
    n = len(s)
    pua = sum((1 for ch in s if '\ue000' <= ch <= '\uf8ff'))
    jp = sum((1 for ch in s if '\u3040' <= ch <= 'ヿ'))
    kan = sum((1 for ch in s if '一' <= ch <= '鿿'))
    if pua > 20 or jp > 20:
        rows.append((pua, jp, kan, i, len(b)))
rows.sort(reverse=True)
print('script-like entries:', len(rows), 'skipped:', zero)
for pua, jp, kan, i, sz in rows[:30]:
    print(f'entry {i}: size {sz} pua {pua} kana {jp} kanji {kan}')
