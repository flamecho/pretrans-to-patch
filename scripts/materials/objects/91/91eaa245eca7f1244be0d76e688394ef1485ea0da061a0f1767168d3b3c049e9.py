"""用指定映射（map_*.pkl）出稿。用法: emit_v2.py map_polished.pkl"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, struct, sys, os
import numpy as np
W = _ptp_config.value('input_c3b3b7de3b')
OUT = _ptp_config.value('input_6f2bc4e946')
MP = sys.argv[1] if len(sys.argv) > 1 else 'map_polished.pkl'
D = pickle.load(open(W + MP, 'rb'))
sym2id = D['sym2id']
chars = D['chars']
M = D['M']
KANA = {}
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
for code, sid in sym2id.items():
    j = ((int(code, 16) >> 8) - 129) * 256 + (int(code, 16) & 255) + 80
    if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438:
        KANA[code] = seq[j]
NAME = 'ダルタニアン'
STRUCT = {'8128': '「', '8129': '」', '8124': '…', '8121': '！', '8160': '？', '812c': '、', '812e': '。'}
BAD = {'8dd7', '81f1', '81e4'}

def one(code):
    if code in KANA:
        return KANA[code]
    if code in STRUCT:
        return STRUCT[code]
    if code in BAD:
        return '〓'
    sid = sym2id.get(code)
    if sid is None or sid >= len(M):
        return '〓'
    mi = M[sid]
    return chars[mi] if 0 <= mi < len(chars) else '〓'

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
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
lines = [decode(m) for m in msgs]
lines = [l for l in lines if l]
with open(OUT + 'マスケティア_dialogue.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    for t in lines:
        f.write(t + '\n')
print('dialogue', len(lines), 'lines', sum((len(t) for t in lines)), 'chars')
for t in lines[8:16]:
    print(' ', t)
d = open(W + 'ar999_0000.bin', 'rb').read()

def marcmap(b):
    cnt = struct.unpack_from('<I', b, 4)[0]
    offs = [struct.unpack_from('<I', b, 8 + 4 * k)[0] for k in range(cnt + 1)]
    return [(offs[k], offs[k + 1]) for k in range(cnt)]

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def codes_of(blob):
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

def best_align(blob):
    """e1 各条起点可能偏移 1 字节：取「码在已知码集内」比例最高的对齐。"""
    best = (0.0, None)
    for st in range(0, 4):
        codes = codes_of(blob[st:])
        if not codes:
            continue
        r = sum((1 for c in codes if c in sym2id)) / len(codes)
        if r > best[0]:
            best = (r, codes)
    return best[1] or []
e1 = d[446592:448448]
e2 = d[448448:452224]
sysl = [decode(best_align(e1[a:b])) for a, b in marcmap(e1)]
sysl = [t for t in sysl if t]
lab = [decode(codes_of(e2[624 + 16 * i:624 + 16 * i + 16])) for i in range(struct.unpack_from('<I', e2, 4)[0])]
lab = [t for t in lab if t]
with open(OUT + 'マスケティア_系统文本.txt', 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('== 菜单/提示 ==\n')
    [f.write(t + '\n') for t in sysl]
    f.write('\n== 标签/词条 ==\n')
    [f.write(t + '\n') for t in lab]
print('system', len(sysl), 'labels', len(lab))
