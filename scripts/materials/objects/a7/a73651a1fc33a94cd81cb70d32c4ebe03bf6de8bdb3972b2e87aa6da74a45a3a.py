"""マスケティア 最终输出 v3：用补全后的消息集（30,820 条）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, struct, numpy as np
W = _ptp_config.value('input_9befa09f83')
OUT = _ptp_config.value('input_a33b80299d')
SRC = W + 'full_msgs_v4.json'
MAP = W + 'bestM7.npy'
OLDLM = W + 'lm.pkl'
msgs = json.load(open(SRC, encoding='utf-8'))
L = pickle.load(open(OLDLM, 'rb'))
chars = sorted([c for c in L['uni'] if c != '\n']) + ['＄']
bestM = np.load(MAP)
old = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
sym2id = {}
for m in old:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
print('distinct codes', len(sym2id), 'bestM len', len(bestM))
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
    j = ((int(code, 16) >> 8) - 129) * 256 + (int(code, 16) & 255) + 80
    if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438:
        KANA[code] = seq[j]
NAME = 'ダルタニアン'

def one(code):
    if code in KANA:
        return KANA[code]
    if code == '8124':
        return '…'
    sid = sym2id.get(code)
    if sid is None or sid >= len(bestM):
        return '〓'
    mi = bestM[sid]
    ch = chars[mi] if mi < len(chars) else ''
    return NAME if ch == '＄' else ch if ch else '〓'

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
un = [c for c in sym2id if c not in KANA and c not in ('8124', '8e13') and (not (sym2id[c] < len(bestM) and (chars[bestM[sym2id[c]]] if bestM[sym2id[c]] < len(chars) else '') not in ('', '＄')))]
print('codes without mapping:', len(un), un[:20])
d = open(W + 'ar999_0000.bin', 'rb').read()

def marcmap(b):
    cnt = struct.unpack_from('<I', b, 4)[0]
    offs = [struct.unpack_from('<I', b, 8 + 4 * k)[0] for k in range(cnt + 1)]
    return [(offs[k], offs[k + 1]) for k in range(cnt)]

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def codes_of(blob):
    """0x0A 是单字节换行；0x00 结束；其余为 2 字节码。"""
    out = []
    i = 0
    n = len(blob)
    while i < n:
        b = blob[i]
        if b == 0:
            break
        if b == 10:
            out.append('0a')
            i += 1
            continue
        if is_lead(b) and i + 1 < n:
            out.append('%02x%02x' % (b, blob[i + 1]))
            i += 2
            continue
        break
    return out
e1 = d[446592:448448]
e2 = d[448448:452224]
sysl = [decode(codes_of(e1[a:b])) for a, b in marcmap(e1)]
sysl = [t for t in sysl if t]
lab = [decode(codes_of(e2[624 + 16 * i:624 + 16 * i + 16])) for i in range(struct.unpack_from('<I', e2, 4)[0])]
lab = [t for t in lab if t]
with open(OUT + 'マスケティア_系统文本.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('== 菜单/提示 ==\n')
    [f.write(t + '\n') for t in sysl]
    f.write('\n== 标签/词条 ==\n')
    [f.write(t + '\n') for t in lab]
print('system', len(sysl), 'labels', len(lab))
