# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""恋は校則に縛られない！（PSP / Vridge・Kadokawa Games）—— sc.cpk 字符集与专用槽。

基础区（code 0..3455）＝ cp932 有效双字节码原码序（与 D3P/STORM LOVER 同版，
实测本作对白全部直读可懂，无需重标定）。

专用槽（code 3456..3519）＝ 本作自用字形槽（52 个），字形由 USRDIR/DATA/lt.bin
（16×16 4bpp，128 B/字形，索引==游戏码）逐槽目视辨读，并以真实台词语境仲裁。
★ 与 STORM LOVER 系不同：槽位分配逐作独立，不可照搬。
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_charset import build_charset
CHARSET = build_charset()
LEVEL2_START = 3456
SPECIAL = {3456: '―', 3458: '丼', 3459: '儘', 3460: '儚', 3462: '凛', 3463: '誉', 3464: '咄', 3465: '嗅', 3466: '嗟', 3467: '囁', 3469: '姜', 3470: '矮', 3471: '恫', 3472: '惧', 3473: '痺', 3474: '麻', 3475: '憑', 3476: '掟', 3477: '揉', 3478: '煽', 3479: '敲', 3480: '晰', 3481: '曖', 3482: '噌', 3483: '鬱', 3484: '墜', 3485: '淹', 3486: '煌', 3487: '璧', 3488: '疵', 3489: '癇', 3490: '皺', 3491: '盒', 3492: '眩', 3493: '羨', 3494: '磋', 3495: '祟', 3496: '筐', 3497: '箋', 3498: '籠', 3499: '絆', 3501: '腑', 3502: '舐', 3503: '菓', 3504: '藉', 3505: '謳', 3506: '贅', 3507: '躾', 3508: '軋', 3509: '轢', 3510: '鑽', 3512: '騙'}
NAME_SURNAME = '真奈部'
NAME_GIVEN = '彩'
UNDECODED = '〔未解析〕'

def decode(ws):
    out = []
    for v in ws:
        if v in SPECIAL:
            out.append(SPECIAL[v])
        elif v < len(CHARSET):
            out.append(CHARSET[v])
        else:
            out.append(UNDECODED)
    return ''.join(out)
