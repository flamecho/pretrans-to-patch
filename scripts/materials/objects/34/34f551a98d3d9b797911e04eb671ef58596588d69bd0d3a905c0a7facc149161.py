"""STORM LOVER V (PSV PCSG00735) —— sc.cpk 自建字符集（最终版 2026-10-11）。

逆向结论（逐位置定值复元，全部经真实台词验证）：
  游戏字符集 = cp932 有效双字节码「原码序」，仅剔除下列 4 组：
      0x81FC            ('◯')        ← 游戏无此字形（唯一"缺口"）
      0x839F-0x83D7     (Greek)
      0x8440-0x8492     (Cyrillic)
      0x849F
  映射 = LIST[code]（**0 偏移**，无加减）。

实证锚点：
  code1='、' 2='。' 3='，' 4='．' 5='・' 8='？' 9='！'
  code24='々'(転校早々) 27='ー'(オーナー) 35='…' 53='「' 54='」' 55='『' 56='』'
  code62='×'(×ボタン) 63='÷'(6÷3) 82='％'(30％) 88='☆' 90='○'(○ボタン)
  code146='０' 147='１'(１００点) 156='Ａ'(Ａランチ) 158='Ｃ'(２－Ｃ) 160='Ｅ'(ＹＥＡＨ)
  code208='ぁ'(〜してるなぁ) 209='あ' 210='ぃ'(かったりぃ) 219='が'
  code2609='酉' 3257='雪' → 假名/汉字一致
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2dadb9e81 as _ptp_config
import struct
SKIP_CODES = [(33276, 33276), (33695, 33751), (33856, 33938), (33951, 33951)]

def build_charset():
    out = []
    for lead in list(range(129, 160)) + list(range(224, 253)):
        for trail in list(range(64, 127)) + list(range(128, 253)):
            v = lead << 8 | trail
            if any((a <= v <= b for a, b in SKIP_CODES)):
                continue
            try:
                s = bytes([lead, trail]).decode('cp932')
            except Exception:
                continue
            if len(s) == 1:
                out.append(s)
    return out
CHARSET = build_charset()
SPECIAL = _ptp_config.value('special_07764bbc00')
LEVEL2_START = 3456
CTRL_THRESHOLD = 65280

def decode_u16(vals):
    """u16 码流 → 文本；code>=0xFF00 视为控制码，输出 \\x00 占位（由调用方切分）。"""
    n = len(CHARSET)
    out = []
    for v in vals:
        if v >= CTRL_THRESHOLD:
            out.append('\x00')
        elif v in SPECIAL:
            out.append(SPECIAL[v])
        elif 0 <= v < n:
            out.append(CHARSET[v])
        else:
            out.append('〓')
    return ''.join(out)
decode_codes = decode_u16
