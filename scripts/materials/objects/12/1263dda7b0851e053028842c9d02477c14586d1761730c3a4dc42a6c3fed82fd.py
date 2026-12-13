raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_5808166197'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_fc1a52ceb8'), 'rb').read()
i = 0
pair = 0
lone = 0
lone_ctx = []
while i < len(d) - 3:
    if d[i:i + 3] == b']\x17\x00':
        if d[i + 3] == 91 and d[i + 5] == 0:
            pair += 1
        else:
            lone += 1
            if len(lone_ctx) < 5:
                lone_ctx.append((i, d[i + 3:i + 6].hex()))
        i += 3
    else:
        i += 1
print('5d17:', pair + lone, '| followed by 5b:', pair, '| truly lone:', lone)
print('lone next-bytes:', [(hex(a), b) for a, b in lone_ctx])
print('5b 2d 00 count:', d.count(b'[-\x00'))
i = 425984
shown = 0
while shown < 4:
    i = d.find(b'[-\x00', i)
    if i < 0:
        break
    if d[i - 1] & 128:
        i += 1
        continue
    lo = max(0, i - 60)
    hi = min(len(d), i + 60)
    print(f'5b2d @{i:#x}: …{decode_text(d[lo:hi])}…')
    shown += 1
    i += 1
