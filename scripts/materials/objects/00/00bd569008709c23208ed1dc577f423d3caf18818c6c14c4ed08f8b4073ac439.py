"""假说 H: gi>=380 的汉字按 JIS 第一水準(区16-47) 读音序排列。解码前若干条消息看是否为日文。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, numpy as np
tbl = []
for lead in list(range(129, 160)) + list(range(224, 253)):
    for trail in range(64, 253):
        if trail == 127:
            continue
        try:
            s = bytes([lead, trail]).decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append(s)

def jis2sjis(ku, ten):
    lead = 129 + (ku - 1) // 2
    trail = 63 + ten if ku % 2 == 1 else 158 + ten
    return bytes([lead, trail])

def jis_set(ku0, ku1):
    out = []
    for ku in range(ku0, ku1 + 1):
        for ten in range(1, 95):
            b = jis2sjis(ku, ten)
            try:
                s = b.decode('cp932')
            except Exception:
                continue
            if len(s) == 1:
                out.append(s)
    return out
L1 = jis_set(16, 47)
L2 = jis_set(48, 84)
print('L1', len(L1), 'L1[0..9]', ''.join(L1[:10]))
print('L2', len(L2), 'L2[0..9]', ''.join(L2[:10]))
KSTART = 380

def ch_of(gi):
    if gi < 129:
        return tbl[gi + 80] if 0 <= gi + 80 < len(tbl) else '〓'
    if gi <= 297:
        return tbl[gi + 80] if 0 <= gi + 80 < len(tbl) else '〓'
    if gi < KSTART:
        return '〓'
    k = gi - KSTART
    if k < len(L1):
        return L1[k]
    k -= len(L1)
    if k < len(L2):
        return L2[k]
    return '〓'
msgs = json.load(open('full_msgs_v4.json', encoding='utf-8'))

def dec(m):
    out = []
    for c in m:
        v = int(c, 16)
        lead, trail = (v >> 8, v & 255)
        if lead == 10 or c == '0a':
            out.append('\n')
            continue
        gi = (lead - 129) * 256 + trail if 129 <= lead <= 159 else None
        if gi is None:
            out.append('〓')
            continue
        out.append(ch_of(gi))
    return ''.join(out)
STRUCT = {33064: '「', 33065: '」', 33060: '…', 33057: '！', 33120: '？', 33068: '、', 33070: '。'}

def dec2(m):
    out = []
    for c in m:
        if c == '0a':
            out.append('\n')
            continue
        v = int(c, 16)
        if v in STRUCT:
            out.append(STRUCT[v])
            continue
        lead, trail = (v >> 8, v & 255)
        gi = (lead - 129) * 256 + trail if 129 <= lead <= 159 else None
        out.append(ch_of(gi) if gi is not None else '〓')
    return ''.join(out)
for i in list(range(0, 8)) + list(range(500, 506)):
    print('%5d | %s' % (i, dec2(msgs[i]).replace('\n', '/')))
