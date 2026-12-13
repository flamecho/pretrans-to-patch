# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""STORM LOVER 夏恋!!（PSP）—— 从 sc.cpk 产出全文本（2026-10-12）。

字符集见 stormlover_natsu_charset.py（基础区同 PSV 版；二级区=本作自用字形槽 SPECIAL）。

命令结构（≥0xFF00，与 PSV 同族，实测）：
  FFF0 <style> <NAME>   说话人名字段 → 丢（§0 不加说话人前缀）
  FFFF       <BODY>     正文框开始（= 一次点击）；其 run 恒为正文
  FFFE       <TEXT>     框内换行；其 run 恒为正文
  FFFB                  消息分隔
  FF0F                  主角一人称宏（私）——实证 `[FF0F]は…` `[FF0F]をここに` `[FF0F]が通う学校`
  FFE6 / FFE7           主角 姓 / 名 占位（五十嵐 / 由奈）——实证 `[FFE6]さん` `[FFE7]さんと一緒に`
  其余 0xFFxx           图标 id / 坐标等脚本参数 → 整段 run 丢弃

主角：**五十嵐 由奈**（vndb c14782，`Name can be changed`）——数据中**只以宏 FFE6/FFE7 出现**。
  ★ 字面「猪狩」＝**猪狩 澪**（vndb c6095，另一名男性角色），**不得混同/改名**（见下方 RENAME 注释）。

清洗：二级未定值槽 → 〔未解析〕；邮件装饰绘文字（3494..3527）→ 按同作 PSV 版口径落地
      （①..⑳・Ⅴ・Ⅹ → 句读「。」；Ⅲ/Ⅳ/Ⅷ → メール/携帯/雨；ｃｍ/ｋｇ・㊤/㊦ 按字面）；
      姓名输入字库网格 / 系统 UI 残留 → 剔除。
用法：python tools/stormlover_natsu_run.py <sc.cpk> <out.txt>
"""
import os, sys, struct, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_natsu_charset import CHARSET, SPECIAL, DECO, LEVEL2_START
from _lib.stormlover_natsu_charset import DECO_SEP, DECO_WORD
from cpk import CPK
C_NAME, C_BOX, C_BR, C_SEP = (65520, 65535, 65534, 65531)
INLINE_CMDS = {C_BOX, C_BR, 65510, 65511, 65295}
NAME_SUB = {65295: '私', 65510: '五十嵐', 65511: '由奈'}
UNDECODED = '〔未解析〕'
RENAME = {}

def toks(d):
    n = len(CHARSET)
    N = len(d) // 2
    vals = struct.unpack_from('<%dH' % N, d, 0)
    out = []
    cur = 0
    run = []
    for v in vals:
        if v >= 65280:
            out.append((cur, run))
            run = []
            cur = v
        else:
            run.append(v)
    out.append((cur, run))
    return out

def words_to_text(ws):
    """段内文本。段尾的未定值槽一并剔除（邮件签尾）。已定值字形（含装饰绘文字）保留。"""
    n = len(CHARSET)
    k = len(ws)
    while k > 0:
        v = ws[k - 1]
        if v in SPECIAL:
            break
        if v in DECO or v >= n or v >= LEVEL2_START:
            k -= 1
        else:
            break
    out = []
    for v in ws[:k]:
        if v in SPECIAL:
            out.append(SPECIAL[v])
            continue
        if v in DECO:
            continue
        if v >= n or v >= LEVEL2_START:
            out.append(UNDECODED)
            continue
        ch = CHARSET[v]
        o = ord(ch)
        if 57344 <= o <= 63743 or ch == '〓':
            out.append(UNDECODED)
        else:
            out.append(ch)
    return ''.join(out)
TEXT_PUNCT = set('\u3000、。「」『』（）【】！？：；…‥・ー～，．‘’“”〔〕―─━')

def _is_text_ch(ch):
    o = ord(ch)
    if 12353 <= o <= 12538 or 19968 <= o <= 40959:
        return True
    if 65296 <= o <= 65370 or 65 <= o <= 122:
        return True
    return ch in TEXT_PUNCT

def _strip_symbols(s):
    i = 0
    while i < len(s):
        if s.startswith(UNDECODED, i) or not _is_text_ch(s[i]):
            i += len(UNDECODED) if s.startswith(UNDECODED, i) else 1
        else:
            break
    s = s[i:].strip()
    s = s.lstrip('、。，．・').strip()
    return s
SEP_CHARS = {SPECIAL[k]: k for k in DECO_SEP if k in SPECIAL}
WORD_CHARS = {SPECIAL[k]: (s, w) for k, (s, w) in DECO_WORD.items() if k in SPECIAL}
_DECO_PUNCT = set('。！？…、」』）〕')
_DECO_WIN = 12

def fix_deco(s):
    out = []
    for ch in s:
        if ch in SEP_CHARS:
            if out and out[-1] not in _DECO_PUNCT:
                out.append('。')
            continue
        if ch in WORD_CHARS:
            word, dup = WORD_CHARS[ch]
            tail = ''.join(out[-_DECO_WIN:])
            if any((d in tail for d in dup)):
                continue
            out.append(word)
            continue
        out.append(ch)
    return ''.join(out)

def extract_entry(d):
    boxes = []
    cur = None
    in_name = False
    for cmd, ws in toks(d):
        if cmd == C_NAME:
            in_name = True
            continue
        if cmd == C_SEP:
            in_name = False
            if cur is not None:
                boxes.append(cur)
                cur = None
            continue
        if cmd == C_BOX:
            in_name = False
            if cur is not None:
                boxes.append(cur)
            cur = [words_to_text(ws)]
            continue
        if cmd == 0 or in_name:
            continue
        if cmd == C_BR:
            if cur is not None:
                cur.append(words_to_text(ws))
            continue
        if cur is not None:
            if cmd in NAME_SUB:
                cur.append(NAME_SUB[cmd])
                if ws:
                    cur.append(words_to_text(ws))
            elif cmd in INLINE_CMDS:
                cur.append(words_to_text(ws))
    if cur is not None:
        boxes.append(cur)
    res = []
    for lines in boxes:
        s = ''.join([lines[0]] + [x.lstrip('\u3000') for x in lines[1:]])
        s = s.strip()
        s = _strip_symbols(s)
        s = fix_deco(s)
        while s.endswith(UNDECODED):
            s = s[:-len(UNDECODED)].rstrip()
        if re.fullmatch('.{1,4}\\uff1a', s):
            continue
        if s in (NAME_SUB[65510] + NAME_SUB[65511], NAME_SUB[65510], NAME_SUB[65511]):
            continue
        if UNDECODED * 2 in s:
            continue
        if re.search('^[\\u30fb\\uff1d\\u3011]|\\u25bc|[\\u309b\\u2261\\u2266\\u2267\\u221e\\u2234\\u2642\\uffe2\\u266d\\u2208]', s):
            continue
        if UNDECODED in s and (not any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' for c in s))):
            continue
        if UNDECODED in s and sum((1 for c in s if 'ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ')) <= 1:
            continue
        if len(s) <= 6 and any((c in s for c in '≠∋¶∧∀∇⊃∈∽∩∪℃′″∑√')):
            continue
        if len(s) <= 4 and s[:1] in '。、，．·' and (not any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' for c in s))):
            continue
        if len(s) <= 4 and any((8448 <= ord(c) <= 9215 or 9312 <= ord(c) <= 9471 or 9632 <= ord(c) <= 10175 or (11776 <= ord(c) <= 11903) for c in s)):
            continue
        if UI_JUNK.search(s):
            continue
        body = s.replace(UNDECODED, '').replace('\u3000', '')
        if body and sum((1 for c in body if _is_text_ch(c))) < len(body) * 0.5:
            continue
        if len(s) >= 2 and _has_content(s):
            res.append(fix_line(s))
    return res
_CHARS_LAUGH = '（笑'
_LAUGH_FULL = '（笑）'

def fix_line(s):
    if _CHARS_LAUGH in s and _LAUGH_FULL not in s:
        s = s.replace(_CHARS_LAUGH, _LAUGH_FULL)
    for _a, _b in RENAME.items():
        s = s.replace(_a, _b)
    return s
UI_JUNK = re.compile('\\u2500-\\u257f|\\u9752[\\u2580-\\u259f]')

def _has_content(s):
    for ch in s:
        if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or '０' <= ch <= 'ｚ' or ('A' <= ch <= 'z') or ('〔' <= ch <= '〕'):
            return True
    return False

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    c = CPK(src)
    entries = sorted([e for e in c.entries if e['name'] and e['name'].isdigit()], key=lambda e: int(e['name']))
    all_lines = []
    for e in entries:
        all_lines.extend(extract_entry(c.raw(e)))
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(all_lines) + '\n')
    print('entries', len(entries), 'lines', len(all_lines), '->', dst)
if __name__ == '__main__':
    main()
