raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_98a23167c5'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_756f110058'), 'rb').read()
p16 = 0
i = 0
while True:
    i = d.find(b'[\x16\x00', i)
    if i < 0:
        break
    p16 += 1
    i += 1
p17 = d.count(b']\x17\x00')
print('5b 16 00 count:', p16, '| 5d 17 00 count:', p17)
name = '将臣くん'.encode('cp932')
print('literal 将臣くん in EVENTSCE:', d.count(name))
import collections
c5b = collections.Counter()
i = 0
while i < len(d) - 3:
    if d[i] == 91 and d[i + 2] == 0:
        c5b[d[i + 1]] += 1
        i += 3
    else:
        i += 1
print('5b XX 00 opcodes:', {hex(k): v for k, v in sorted(c5b.items())})
i = 0
shown = 0
while shown < 6:
    i = d.find(b']\x17\x00[\x16\x00', i)
    if i < 0:
        break
    lo = max(0, i - 60)
    hi = min(len(d), i + 80)
    print(f'--- @{i:#x}:', decode_text(d[lo:hi]))
    shown += 1
    i += 1
