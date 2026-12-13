"""恋は校則に縛られない！（PSP / Vridge・Kadokawa Games）—— sc.cpk 字符集与专用槽。

基础区（code 0..3455）＝ cp932 有效双字节码原码序（与 D3P/STORM LOVER 同版，
实测本作对白全部直读可懂，无需重标定）。

专用槽（code 3456..3519）＝ 本作自用字形槽（52 个），字形由 USRDIR/DATA/lt.bin
（16×16 4bpp，128 B/字形，索引==游戏码）逐槽目视辨读，并以真实台词语境仲裁。
★ 与 STORM LOVER 系不同：槽位分配逐作独立，不可照搬。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2dadb9e81 as _ptp_config
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_charset import build_charset
CHARSET = build_charset()
LEVEL2_START = 3456
SPECIAL = _ptp_config.value('special_2ed7990d59')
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
