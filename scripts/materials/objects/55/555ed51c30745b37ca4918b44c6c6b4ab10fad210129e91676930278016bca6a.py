raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_5278c0cd52'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_c43d30781d'), 'rb').read()
i = d.find('チャイム'.encode('cp932'))
lo = max(0, i - 260)
hi = i + 30
seg = d[lo:hi]
print('=== チャイム ctx dec:')
print(seg.decode('cp932', errors='replace'))
print()
k = '望美'.encode('cp932')
j = d.find(k)
print('=== first 望美 @', hex(j))
print(d[max(0, j - 60):j + 40].hex())
print(d[max(0, j - 60):j + 40].decode('cp932', errors='replace'))
t = open(_ptp_config.value('input_f1a4a96110'), 'rb').read()
kk = '望美'.encode('cp932')
idx = []
p = 0
while True:
    p = t.find(kk, p)
    if p < 0:
        break
    idx.append(p)
    p += 1
print('望美 in tab_4004:', len(idx), 'times, first offsets:', [hex(x) for x in idx[:6]])
for x in idx[:6]:
    print(f'  @{x:#x}: {t[max(0, x - 16):x + 20].hex()}')
