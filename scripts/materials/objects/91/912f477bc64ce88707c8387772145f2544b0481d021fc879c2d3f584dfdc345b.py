"""STORM LOVER 2nd V (PSV PCSG00736) —— sc.cpk 自建字符集（二级自定义槽）。

基础区（code < 3456）与 STORM LOVER V 同版：char = CHARSET[code]
（cp932 有效双字节码原码序，仅剔 0x81FC + Greek + Cyrillic + 0x849F），
实现见 tools/stormlover_charset.py。

★ 二级区（code >= 3456）= 本作**自用字形槽**：`char = CHARSET[code]` 在此不成立。
  本表由 USRDIR/lt.bin（36×36 4bpp 字形图集，648B/字形，**字形索引==游戏码**）
  逐个渲染辨字 + 真实台词上下文仲裁得出。用法同 stormlover_charset：SPECIAL[code]。

  关键证据（真实台词）：
    3470 囁（耳元で囁く）  3473 埃（砂埃）      3475 奢（寿司奢る）
    3476 姜（生姜）        3477 媚（風光明媚）  3479 屁（屁理屈）
    3480 巫（巫女服）      3481 彗（彗星）      3485 惧（絶滅危惧種）
    3487 憫（不憫で）      3489 拗（拗ねてる）  3491 揉（肩を揉む）
    3497 曖/3498 朦/3499 朧（曖昧・朦朧）        3501 栞（栞を作る）
    3503 椒（青椒肉絲）    3505 檻（愛の檻）    3520 璧（完璧）
    3529 瞑（片目を瞑る）  3530 磋（切磋琢磨）  3531 箋（処方箋）
    3536 絆（この絆）      3537 絲（青椒肉絲）  3538 綺（綺麗）
    3540 罠（ヤツらの罠）  3541 羹（羊羹）      3545 藪（藪蛇）
    3547 藉（狼藉者）      3549 褪（色褪せる）  3551 貪（貪欲）
    3553 贅（贅沢）        3565 餃（餃子）      3566 饅（饅頭）
    3568 騙（騙される）    3621 翔（天翔）      3623 蹤（失踪）
  尾块（与 V 同构，整体 +46）：3570 ｃｍ / 3571 ｋｇ / 3572-3591 ①..⑳ /
    3592-3601 Ⅰ..Ⅹ / 3602 ㊤ / 3603 ㊦

  未定值槽位 → 〔未解析〕（禁猜测）。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2dadb9e81 as _ptp_config
import struct
from _lib.stormlover_charset import CHARSET
LEVEL2_START = 3456
CTRL_THRESHOLD = 65280
SPECIAL = _ptp_config.value('special_03b23b085b')
DECO_SEP = set(list(range(3572, 3592)) + [3596, 3601])
DECO_WORD = {3594: ('メール', ('メール', 'メアド')), 3595: ('携帯', ('携帯', '電話', 'スマホ', 'ケータイ', 'パソコン')), 3599: ('雨', ('雨',))}

def decode_u16(vals):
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
