raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, struct, os
import numpy as np
W = _ptp_config.value('input_ce35aa23e5')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
uni = pickle.load(open(W + 'lm.pkl', 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(W + 'bestM7.npy')
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
print('distinct codes in msgs:', len(sym2id), 'chars:', len(chars), 'bestM len:', len(bestM))

def dec_codes(codes):
    out = []
    for c in codes:
        if c == '0a':
            continue
        if c in sym2id:
            mi = bestM[sym2id[c]]
            out.append(chars[mi] if mi < len(chars) else '')
        else:
            out.append('?')
    return ''.join(out).strip()
d = open(W + 'ar999_0000.bin', 'rb').read()
assert d[:4] == b'MARC'
cnt = struct.unpack_from('<I', d, 4)[0]
entries = []
o = 8
for i in range(cnt):
    off = struct.unpack_from('<I', d, o)[0]
    end = struct.unpack_from('<I', d, o + 4)[0]
    entries.append((off, end))
    o += 8
print('MARC entries:', cnt)
off2, end2 = entries[1]
e1 = d[off2:end2]
print('e1 magic:', e1[:4])
subs = []
if e1[:4] == b'MARC':
    c2 = struct.unpack_from('<I', e1, 4)[0]
    o2 = 8
    for i in range(c2):
        so = struct.unpack_from('<I', e1, o2)[0]
        se = struct.unpack_from('<I', e1, o2 + 4)[0]
        subs.append((so, se))
        o2 += 8
print('e1 sub entries:', len(subs))
lines = []
for i, (so, se) in enumerate(subs):
    blob = e1[so:se].split(b'\x00')[0]
    codes = []
    k = 0
    while k + 1 < len(blob):
        codes.append('%02x%02x' % (blob[k], blob[k + 1]))
        k += 2
    if k < len(blob):
        codes.append('%02x' % blob[k])
    lines.append(dec_codes(codes))
open(W + 'e1_decoded.txt', 'w', encoding='utf-8').write('\n'.join(lines))
print('wrote e1_decoded.txt')
for l in lines:
    print(repr(l))
