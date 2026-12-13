raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from collections import Counter
W = _ptp_config.value('input_b9295886f1')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
cnt = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cnt[c] += 1
seq = []
for lead in range(129, 256):
    if 160 <= lead <= 223:
        continue
    if lead in (253, 254, 255):
        continue
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1:
                seq.append((lead << 8 | trail, ch))
        except Exception:
            pass
print('n=', len(seq))
pos = {code: i for i, (code, ch) in enumerate(seq)}
print('pos A', pos.get(33440), 'pos h', pos.get(33521))
off = 130 - pos[33440]
print('off=', off)

def dec(code):
    v = int(code, 16)
    i = (v >> 8 - 129) * 256 if False else ((v >> 8) - 129) * 256 + (v & 255)
    j = i + off
    if 0 <= j < len(seq):
        return seq[j][1]
    return None
for c in ['8124', '812e', '812c', '8160', '8121', '8128', '81f9', '81e2', '8184', '81ae', '8664', '825f', '8100', '81ff', '81d3', '81a1']:
    print(c, cnt[c], repr(dec(c)))
