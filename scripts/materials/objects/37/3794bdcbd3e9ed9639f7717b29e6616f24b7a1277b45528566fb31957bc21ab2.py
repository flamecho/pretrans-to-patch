# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""STORM LOVER 夏恋!!（PSP / ULJM-05858?）—— sc.cpk 自建字符集（2026-10-12）。

引擎与 PSV 版《STORM LOVER V》《STORM LOVER 2nd V》同族（D3Publisher / CRI CPK / 自建位图字体）。

## 基础区（code < 3456）
与 PSV 版**同版**：char = CHARSET[code]
  CHARSET = cp932 有效双字节码「原码序」，剔 {0x81FC} + Greek(0x839F-0x83D7)
            + Cyrillic(0x8440-0x8492) + {0x849F}
  覆盖 cp932 0x8140..0x9872 = JIS X 0208 第 1〜47 区（符号 + 假名 + **JIS 一级汉字全部**）。
  实证：code566='一' / 1335='口' / 3443='惑'(迷惑) / 3449='詫'(お詫び) / 3455='腕'。

## 二级区（code ≥ 3456）= 本作自用字形槽
`CHARSET[code]` 在此是 cp932 基线假象（给出 弌丐丕个丱… = JIS 第 48 区原序），**不成立**。
槽内实际字形用 `USRDIR/lt.bin`（18×18 4bpp 字形图集，字形索引==游戏码）逐槽渲染 + 真实台词上下文仲裁定值。

★ 重要结构发现：**槽序 ≈ 被用到的 JIS 二级汉字的 JIS 码升序**（3457→3492 共 36 槽近单调），
  可作强约束（本次据此纠正 3470=揉 / 3476=炒 / 3480=睨，排除 3485 区的误读）。

## 装饰绘文字（邮件絵文字）
code `3494..3527` 区 = **邮件装饰绘文字**（游戏自身文本称之为「絵文字」，见 `絵文字は使う？`）。
★ 已证 = **PSV 版尾块 `3524..3557` 整体 −30**（槽数 34↔34；`3494/3495` 全期 0 次＝ｃｍ/ｋｇ 未用；
末两槽字形读出 ㊤/㊦，与 PSV 版同位）⇒ `ｃｍ/ｋｇ/①..⑳/Ⅰ..Ⅹ/㊤/㊦`。
落地口径与同作 PSV《2nd V》一致（`DECO_SEP` / `DECO_WORD` ＋ run 的 `fix_deco()`）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_charset import CHARSET
LEVEL2_START = 3456
SPECIAL = {3456: '―', 3457: '几', 3458: '咤', 3459: '囁', 3460: '囃', 3461: '奢', 3462: '尻', 3463: '巫', 3464: '彗', 3465: '惧', 3466: '愴', 3467: '憑', 3468: '憫', 3469: '拗', 3470: '揉', 3471: '摽', 3472: '曖', 3473: '鬱', 3474: '淹', 3475: '澪', 3476: '炒', 3477: '璧', 3478: '癪', 3479: '眩', 3480: '睨', 3481: '瞑', 3482: '絆', 3483: '綺', 3484: '罠', 3485: '顰', 3486: '謳', 3487: '贅', 3488: '逎', 3489: '遝', 3490: '頷', 3491: '餃', 3492: '饒', 3493: '貶', 3494: 'ｃｍ', 3495: 'ｋｇ', 3496: '①', 3497: '②', 3498: '③', 3499: '④', 3500: '⑤', 3501: '⑥', 3502: '⑦', 3503: '⑧', 3504: '⑨', 3505: '⑩', 3506: '⑪', 3507: '⑫', 3508: '⑬', 3509: '⑭', 3510: '⑮', 3511: '⑯', 3512: '⑰', 3513: '⑱', 3514: '⑲', 3515: '⑳', 3516: 'Ⅰ', 3517: 'Ⅱ', 3518: 'Ⅲ', 3519: 'Ⅳ', 3520: 'Ⅴ', 3521: 'Ⅵ', 3522: 'Ⅶ', 3523: 'Ⅷ', 3524: 'Ⅸ', 3525: 'Ⅹ', 3526: '㊤', 3527: '㊦'}
DECO_SEP = set(range(3496, 3526))
DECO_WORD = {}
DECO_START, DECO_END = (3528, 3535)
DECO = set(range(DECO_START, DECO_END + 1))
FONT_GLYPHS = 3577

def decode_u16(vals, undecoded='〔未解析〕'):
    """u16 码流 → 文本（调试用；提取器用 stormlover_natsu_run.toks）。"""
    n = len(CHARSET)
    out = []
    for v in vals:
        if v >= 65280:
            out.append('\x00')
        elif v in SPECIAL:
            out.append(SPECIAL[v])
        elif v in DECO:
            out.append('')
        elif 0 <= v < n:
            out.append(CHARSET[v])
        else:
            out.append(undecoded)
    return ''.join(out)
