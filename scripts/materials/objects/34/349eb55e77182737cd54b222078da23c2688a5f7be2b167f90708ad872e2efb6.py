raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_e359cf911d'), 'rb').read()
i = 100
seq = []
n = 0
while i < 11824 and n < 600:
    if d[i] == 16 and d[i + 1] == 0 and (d[i + 2] == 0):
        tag = d[i + 3]
        if tag == 8:
            L = struct.unpack_from('<I', d, i + 4)[0]
            t = d[i + 8:i + 8 + L].decode('cp932', errors='replace')
            seq.append(('s', t))
            i = i + 8 + L
            n += 1
            continue
        elif tag == 2:
            v = struct.unpack_from('<I', d, i + 4)[0]
            seq.append(('i', v))
            i = i + 8
            n += 1
            continue
        elif tag == 3:
            v = struct.unpack_from('<f', d, i + 4)[0]
            seq.append(('f', v))
            i = i + 8
            n += 1
            continue
        else:
            print('unknown tag', hex(tag), 'at', hex(i))
            break
    else:
        print('frame mismatch at', hex(i), d[i:i + 8].hex())
        break
print('parsed', len(seq))
from collections import Counter
print(Counter((k for k, _ in seq)))
for j, (k, v) in enumerate(seq):
    if k == 's' and v in ('text', 'label', 'eol', 'p', 'voice', 'disp', '‥‥‥‥。', 'left', 'ch', 'frame', 'dispname'):
        print(f'seq[{j}] = {v!r}')
    if k == 'i':
        pass
ints = [(j, v) for j, (k, v) in enumerate(seq) if k == 'i']
print('first 20 ints:', ints[:20])
