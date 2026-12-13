raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_1fe95cfa08'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_80155fb3cc'), 'rb').read()
print('size', len(d))
print('head 64B:', d[:64].hex())
k = '鎌倉'.encode('cp932')
i = 0
occ = []
while True:
    i = d.find(k, i)
    if i < 0:
        break
    occ.append(i)
    i += 1
print('鎌倉 at:', [hex(x) for x in occ])
for pos in occ[:5]:
    lo = max(0, pos - 96)
    hi = min(len(d), pos + 96)
    print(f'=== @{pos:#x}')
    print('hex:', d[lo:hi].hex())
    print('dec:', decode_text(d[lo:hi]).replace('\n', '⏎'))
