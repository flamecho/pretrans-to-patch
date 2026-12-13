raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from collections import Counter
W = _ptp_config.value('input_31c70331cc')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
cnt = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cnt[c] += 1

def sjis_seq():
    seq = []
    for lead in range(129, 256):
        if 160 <= lead <= 223:
            continue
        if lead == 253 or lead == 254 or lead == 255:
            continue
        for trail in list(range(64, 127)) + list(range(128, 253)):
            b = bytes([lead, trail])
            try:
                ch = b.decode('cp932')
                if len(ch) == 1:
                    seq.append(lead << 8 | trail, ch)
            except Exception:
                pass
    return seq
seq = sjis_seq()
print('total assigned SJIS dbl chars:', len(seq))
pos = {code: i for i, (code, ch) in enumerate(seq)}
c2ch = {code: ch for code, ch in seq}
A = 33440
print('pos of あ:', pos.get(A))
print('pos of ん:', pos.get(33521))
idx_a = pos[A]
print('offset = 130-pos(あ) =', 130 - idx_a)
off = 130 - idx_a
tests = {'8124': None, '8182': 'あ', '81d3': 'ん', '81a3': 'っ', '81ae': 'の', '819f': 'た', '81cb': 'る', '81c2': 'も'}
ok = 0
bad = 0
for c in cnt:
    i = ((int(c, 16) >> 8) - 129) * 256 + (int(c, 16) & 255)
    j = i + off
    if 0 <= j < len(seq):
        ok += 1
    else:
        bad += 1
print('in-range ok', ok, 'oor', bad)

def dec(code):
    i = ((int(code, 16) >> 8) - 129) * 256 + (int(code, 16) & 255)
    j = i + off
    if 0 <= j < len(seq):
        return (seq[j][1], seq[j][0])
    return (None, None)
for c in ['8124', '812e', '812c', '8160', '8121', '8128', '81f9', '81e2', '8184', '81ae', '8664', '825f', '8100', '81ff']:
    ch, sc = dec(c)
    print('code %s cnt %d -> list[%d+%d] sjis %s = %r' % (c, cnt[c], ((int(c, 16) >> 8) - 129) * 256 + (int(c, 16) & 255), off, hex(sc) if sc else None, ch))
