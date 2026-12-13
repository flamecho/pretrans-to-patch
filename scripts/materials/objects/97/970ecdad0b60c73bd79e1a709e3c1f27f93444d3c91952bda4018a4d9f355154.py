raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_17421d8924'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_08f745aa39'), 'rb').read()
pat = b'[\x16\x00'
i = 0
occ = []
while True:
    i = d.find(pat, i)
    if i < 0:
        break
    occ.append(i)
    i += 1
print('total', len(occ))
step = max(1, len(occ) // 18)
for k in range(0, len(occ), step):
    pos = occ[k]
    lo = max(0, pos - 90)
    hi = min(len(d), pos + 90)
    txt = decode_text(d[lo:hi])
    print(f'--- @{pos:#x}: …{txt}…')
