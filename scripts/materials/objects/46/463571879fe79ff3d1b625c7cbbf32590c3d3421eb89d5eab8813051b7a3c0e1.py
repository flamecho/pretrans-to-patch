raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
from collections import Counter
W = _ptp_config.value('input_d6f790b01f')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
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
pos = {code: i for i, (code, ch) in enumerate(seq)}
print('seq len', len(seq), 'pos(ぁ)=', pos.get(33439), 'pos(あ)=', pos.get(33440), 'pos(ん)=', pos.get(33521))
off = 80

def dec_one(code):
    v = int(code, 16)
    lead = v >> 8
    trail = v & 255
    if lead < 129 or lead > 159:
        return None
    i = (lead - 129) * 256 + trail
    j = i + off
    if 0 <= j < len(seq):
        return seq[j][1]
    return None
sample = 0
for m in msgs[:6]:
    print(''.join((dec_one(c) or '<%s>' % c for c in m)))
print('---- middle sample ----')
for m in msgs[15000:15006]:
    print(''.join((dec_one(c) or '<%s>' % c for c in m)))
allc = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            allc[c] += 1
miss = [c for c in allc if dec_one(c) is None]
print('codes total', len(allc), 'undecodable', len(miss), 'sample miss', miss[:20])
tot = sum(allc.values())
covered = sum((n for c, n in allc.items() if dec_one(c) is not None))
print('char coverage %.2f%%' % (100 * covered / tot))
