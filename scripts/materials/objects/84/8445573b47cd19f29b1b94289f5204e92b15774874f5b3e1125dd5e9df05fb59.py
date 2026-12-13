raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_22639bfec5'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_138f253cc5'), 'rb').read()
k = '望美望美'.encode('cp932')
i = d.find(k)
print('literal 望美望美 in EVENTSCE at:', hex(i) if i >= 0 else None)
if i >= 0:
    lo = max(0, i - 80)
    hi = min(len(d), i + 120)
    print('hex:', d[lo:hi].hex())
    print('dec:', decode_text(d[lo:hi]))
k1 = '望美'.encode('cp932')
j = 0
found = 0
while found < 5:
    j = d.find(k1, j)
    if j < 0:
        break
    if d[j - 3:j] == b']\x17\x00' or d[j - 6:j - 3] == b']\x17\x00':
        lo = max(0, j - 60)
        hi = min(len(d), j + 80)
        print(f'--- 5d17+望美text @{j:#x}:', decode_text(d[lo:hi]))
        found += 1
    j += 1
