raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_5913adad98'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_67495ab690'), 'rb').read()
s0 = 50103
start = s0
while start - 16 >= 0:
    blk = d[start - 16:start]
    t = blk.split(b'\x00')[0]
    if len(t) > 0 and len(t) < 14 and t[0] & 128:
        start -= 16
    else:
        break
print('region start:', hex(start), 'records before ヒノエくん:', (s0 - start) // 16)
n = (len(d) - start) // 16
recs = []
for i in range(n):
    b = d[start + i * 16:start + i * 16 + 16]
    t = b.split(b'\x00')[0]
    recs.append(decode_text(t) if t else '')
for i in range(max(0, (s0 - start) // 16 - 8), (s0 - start) // 16 + 30):
    mark = ' <== 0x16' if i == 22 else ' <== 0x15' if i == 21 else ' <== 0x17' if i == 23 else ''
    print(f'rec {i:4d} (0x{i:02x}): {recs[i]!r}{mark}')
