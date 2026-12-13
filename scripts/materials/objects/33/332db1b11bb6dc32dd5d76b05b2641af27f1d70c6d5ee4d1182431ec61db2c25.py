"""マスケティア 最终输出：主剧本 + 系统/UI 文本。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, struct, numpy as np
W = _ptp_config.value('input_7eea172000')
OUT = _ptp_config.value('input_56488766f1')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
L = pickle.load(open(W + 'lm.pkl', 'rb'))
uni = L['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(W + 'bestM7.npy')
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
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
                seq.append(ch)
        except Exception:
            pass
KANA = {}
for code in sym2id:
    i = ((int(code, 16) >> 8) - 129) * 256 + (int(code, 16) & 255)
    j = i + 80
    if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438:
        KANA[code] = seq[j]
NAME = 'ダルタニアン'

def one(code):
    if code in KANA:
        return KANA[code]
    if code == '8124':
        return '…'
    if code not in sym2id:
        return ''
    mi = bestM[sym2id[code]]
    ch = chars[mi] if mi < len(chars) else ''
    return NAME if ch == '＄' else ch

def decode(codes):
    out = []
    i = 0
    n = len(codes)
    while i < n:
        c = codes[i]
        if c == '0a':
            i += 1
            continue
        if c == '8e13':
            j = i
            while j < n and codes[j] == '8e13':
                j += 1
            out.append(NAME)
            i = j
            continue
        out.append(one(c))
        i += 1
    return ''.join(out).strip()
lines = []
for m in msgs:
    t = decode(m)
    if t:
        lines.append(t)
with open(OUT + 'マスケティア_dialogue.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    for t in lines:
        f.write(t + '\n')
print('dialogue lines', len(lines), 'chars', sum((len(t) for t in lines)))
d = open(W + 'ar999_0000.bin', 'rb').read()

def marcmap(b):
    cnt = struct.unpack_from('<I', b, 4)[0]
    offs = [struct.unpack_from('<I', b, 8 + 4 * k)[0] for k in range(cnt + 1)]
    return [(offs[k], offs[k + 1]) for k in range(cnt)]

def codes_of(blob):
    out = []
    i = 0
    while i + 1 < len(blob):
        c = blob[i] << 8 | blob[i + 1]
        i += 2
        if c == 0:
            break
        out.append('%04x' % c)
    return out
e1 = d[446592:448448]
e2 = d[448448:452224]
syslines = []
for a, b in marcmap(e1):
    t = decode(codes_of(e1[a:b]))
    if t:
        syslines.append(t)
e2lines = []
for i in range(struct.unpack_from('<I', e2, 4)[0]):
    slot = e2[624 + 16 * i:624 + 16 * i + 16]
    t = decode(codes_of(slot))
    if t:
        e2lines.append(t)
with open(OUT + 'マスケティア_系统文本.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('== 菜单/提示 ==\n')
    for t in syslines:
        f.write(t + '\n')
    f.write('\n== 标签/词条 ==\n')
    for t in e2lines:
        f.write(t + '\n')
print('system lines', len(syslines), 'labels', len(e2lines))
for t in syslines[:6]:
    print(' ', t)
