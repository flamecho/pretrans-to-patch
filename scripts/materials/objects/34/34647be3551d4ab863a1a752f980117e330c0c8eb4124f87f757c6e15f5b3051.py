"""マスケティア 文本输出：使用 SA 映射 + 精确假名覆盖。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, numpy as np
W = _ptp_config.value('input_9906c7bc33')
OUT = _ptp_config.value('input_7b1dd93fab')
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
print('kana overrides:', len(KANA))
NAME = 'ダルタニアン'

def dec(m):
    out = []
    for c in m:
        if c == '0a':
            continue
        if c in KANA:
            out.append(KANA[c])
            continue
        if c == '8e13':
            out.append(NAME)
            continue
        if c == '8124':
            out.append('…')
            continue
        if c not in sym2id:
            continue
        mi = bestM[sym2id[c]]
        ch = chars[mi] if mi < len(chars) else ''
        if ch == '＄':
            ch = NAME
        out.append(ch)
    return ''.join(out).strip()
lines = []
for m in msgs:
    t = dec(m)
    if t:
        lines.append(t)
with open(OUT + 'マスケティア_dialogue.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    for t in lines:
        f.write(t + '\n')
print('lines:', len(lines), 'chars:', sum((len(t) for t in lines)))
for t in lines[:20]:
    print(' ', t)
print('...')
for t in lines[5000:5012]:
    print(' ', t)
