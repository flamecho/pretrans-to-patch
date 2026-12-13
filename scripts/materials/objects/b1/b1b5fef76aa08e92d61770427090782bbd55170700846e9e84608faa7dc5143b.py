raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_4d3c6a25d9'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_88727a8322'), 'rb').read()
pat = b']\x17\x00'
i = 0
occ = []
while True:
    i = d.find(pat, i)
    if i < 0:
        break
    nxt = d[i + 3:i + 6] == b'[\x16\x00'
    occ.append((i, nxt))
    i += 1
pair = sum((1 for _, x in occ if x))
print('5d17 total:', len(occ), 'followed by 5b16:', pair, 'lone:', len(occ) - pair)
lone = [p for p, x in occ if not x]
step = max(1, len(lone) // 12)
for k in range(0, len(lone), step):
    pos = lone[k]
    lo = max(0, pos - 70)
    hi = min(len(d), pos + 70)
    print(f'--- @{pos:#x}: …{decode_text(d[lo:hi])}…')
