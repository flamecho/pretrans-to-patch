# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""リトルアンカー（PS2-JP / SLPS-25929 / Vridge）全文本提取。

链路：ISO9660 → DATA/SC.AFS（CRI AFS，457 条目 = 每个场景一个 .obj 槽）
      → 每条目内 u16 码流：FFF0 记录头 → 名字段 → FFFF → 正文 → FFFE 软换行 → FFFB/FFFD 点击

字符集：与 STORM LOVER / 花宵 / カスタムドライブ 同族（Vridge 自建 SJIS 索引码，
        0 偏移，code=CHARSET 下标）。code>=3456 为**本作自用字形槽**，逐位置定值。
控制码 >=0xF000；0xFFE6=姓（天城）/0xFFE7=名（藍澄）= 主人公名插入宏。
"""
import hashlib
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_charset import CHARSET as L
HERE = os.path.dirname(os.path.abspath(__file__))
AFS = os.path.join(HERE, '..', __import__('os').environ.get('PRETRANS_PATH_DD0BFD8D2ABE', 'work'), 'DATA', 'DATA', 'SC.AFS')
OUT = os.path.join(HERE, '..', '提取结果', '[PS2-JP]リトルアンカー.txt')
EOF_OP = (65531, 65533)
SOFT_BREAK = 65534
SKIP_OP = 65523
MACRO = {65510: '天城', 65511: '藍澄'}
LV2 = {3456: '―', 3457: '几', 3458: '刹', 3459: '咎', 3460: '嗤', 3461: '俺', 3464: '騒', 3465: '嗅', 3466: '私', 3467: '贄', 3468: '埃', 3469: '墟', 3470: '救', 3471: '媚', 3472: '峙', 3473: '徊', 3474: '徘', 3475: '惧', 3476: '悧', 3477: '慄', 3478: '憑', 3479: '憫', 3480: '懺', 3481: '虐', 3482: '抉', 3483: '拗', 3484: '拿', 3485: '拮', 3486: '捏', 3487: '揉', 3488: '攻', 3489: '摯', 3490: '曖', 3492: '杞', 3493: '梳', 3494: '楔', 3495: '殲', 3496: '洒', 3497: '淹', 3498: '激', 3499: '卑', 3500: '劣', 3501: '珈', 3502: '琲', 3504: '璧', 3505: '疇', 3506: '痍', 3507: '痺', 3508: '皺', 3509: '盪', 3510: '眈', 3511: '眩', 3512: '睨', 3513: '醒', 3514: '竄', 3516: '絆', 3517: '綺', 3518: '縷', 3519: '罠', 3520: '翔', 3521: '腑', 3522: '膠', 3523: '蔑', 3524: '茹', 3525: '藪', 3526: '藉', 3527: '蠢', 3528: '褄', 3530: '詭', 3531: '戒', 3532: '煽', 3533: '貪', 3534: '妨', 3535: '贅', 3536: '贖', 3538: '〔未解析〕', 3537: '〔未解析〕', 3539: '響', 3540: '〔未解析〕', 3541: '〔未解析〕', 3542: '鏤', 3543: '闊', 3544: '卑', 3545: '隕', 3546: '頷', 3547: '狙', 3548: '騙', 3549: '鴦', 3550: '遥'}

def decode(code):
    if code in MACRO:
        return MACRO[code]
    if code in LV2:
        return LV2[code]
    if 0 < code < 3456 and code < len(L):
        return L[code]
    if code in (0,):
        return ''
    return '〔未解析〕'

def parse_entries(d):
    n = struct.unpack_from('<I', d, 4)[0]
    out = []
    for i in range(n):
        o, s = struct.unpack_from('<II', d, 8 + i * 8)
        out.append(d[o:o + s])
    return out

def entry_names(d):
    n = struct.unpack_from('<I', d, 4)[0]
    o, s = struct.unpack_from('<II', d, 8 + (n - 1) * 8)
    base = o + s
    names = []
    for i in range(n):
        r = d[base + i * 48:base + (i + 1) * 48]
        names.append(r[:32].split(b'\x00')[0].decode('latin1'))
    return names

def records(buf):
    """yield (name_codes, body_codes) —— 一条 = 一个文本框 = 一次点击"""
    v = list(struct.unpack_from('<%dH' % (len(buf) // 2), buf, 0))
    starts = [k for k, x in enumerate(v) if x == 65520]
    for j, st in enumerate(starts):
        en = starts[j + 1] if j + 1 < len(starts) else len(v)
        seg = v[st:en]
        if SKIP_OP in seg or 65535 not in seg:
            continue
        fi = seg.index(65535)
        name = [x for x in seg[2:fi] if 0 < x < 61440]
        body = []
        for x in seg[fi + 1:]:
            if x in EOF_OP:
                break
            body.append(x)
        yield (name, body)

def body_text(body):
    out = []
    for x in body:
        if x == SOFT_BREAK:
            continue
        if x in MACRO:
            out.append(MACRO[x])
            continue
        if x >= 61440:
            continue
        out.append(decode(x))
    return ''.join(out)

def build():
    d = open(AFS, 'rb').read()
    ents = parse_entries(d)
    names = entry_names(d)
    lines = []
    seen = {}
    stat = {'dup_files': 0, 'recs': 0}
    for i, buf in enumerate(ents):
        if i == 0:
            continue
        h = hashlib.md5(buf).hexdigest()
        if h in seen:
            stat['dup_files'] += 1
            continue
        seen[h] = names[i] if i < len(names) else str(i)
        for name, body in records(buf):
            t = body_text(body)
            if not t:
                continue
            stat['recs'] += 1
            lines.append(t)
    return (lines, stat)
if __name__ == '__main__':
    lines, stat = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        for t in lines:
            f.write(t + '\n')
    print('lines', len(lines), stat)
