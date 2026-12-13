# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""STORM LOVER V (PSV PCSG00735) —— 从 sc.cpk 产出全文本（2026-10-11）。

字符集见 stormlover_charset.py（cp932 原序，剔 0x81FC/Greek/Cyrillic/0x849F，0 偏移）。

命令结构（≥0xFF00，实测）：
  fff0 <style> <NAME>   说话人名字段 → 丢（不加说话人前缀）
  ffff       <BODY>     正文框开始（= 一次点击）；其 run 恒为正文
  fffe       <TEXT>     框内换行；其 run 恒为正文
  fffb                  消息分隔
  其它命令(ff33/ff32/ff68/ff31/ff08/…)：**run 含平假名 ⇒ 正文（ff08=一人称「私」），
      否则为脚本参数（图标/坐标等 gaiji），丢弃。**
主角 = 五十嵐 由奈（vndb c14782 / ELF 名字输入表）；只经宏 FFE6(姓)/FFE7(名) 出现。
字面「猪狩」= 配角 **猪狩 澪**（男，vndb c6095 / 名字槽 3458），**不可批量替换**。
清洗：`弌`(0x5F0C) 为ルビ结束标记 → 删；PUA/越界码 → `〔未解析〕`；纯符号/单字符行 → 删。
"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.stormlover_charset import CHARSET, SPECIAL, LEVEL2_START
from cpk import CPK
C_NAME, C_BOX, C_BR, C_SEP = (65520, 65535, 65534, 65531)
INLINE_CMDS = {C_BOX, C_BR, 65510, 65511, 65533}
NAME_SUB = {65288: '私', 65510: '五十嵐', 65511: '由奈'}
RENAME = {}
RUBY_MARK = '弌'
UNDECODED = '〔未解析〕'

def _hira(v, n):
    return 0 <= v < n and 'ぁ' <= CHARSET[v] <= 'ゖ'

def _kata(v, n):
    return 0 <= v < n and 'ァ' <= CHARSET[v] <= 'ヺ'

def toks(d):
    """→ [(cmd, [words]), ...]；cmd=0 为文件头裸数据（丢弃）。"""
    n = len(CHARSET)
    N = len(d) // 2
    vals = struct.unpack_from('<%dH' % N, d, 0)
    out = []
    i = 0
    cur = 0
    run = []
    while i < N:
        v = vals[i]
        if v >= 65280:
            out.append((cur, run))
            run = []
            cur = v
        else:
            run.append(v)
        i += 1
    out.append((cur, run))
    return out

def _is_unknown_slot(v):
    if v in SPECIAL:
        return False
    return v >= LEVEL2_START

def words_to_text(ws):
    """段内文本；**段尾的未知字形槽 / 越界码**（邮件签尾图标等）一并剔除。"""
    n = len(CHARSET)
    k = len(ws)
    while k > 0:
        v = ws[k - 1]
        if v >= n or _is_unknown_slot(v):
            k -= 1
        else:
            break
    out = []
    for v in ws[:k]:
        if v in SPECIAL:
            out.append(SPECIAL[v])
            continue
        if v >= n:
            out.append(UNDECODED)
            continue
        if v >= LEVEL2_START:
            out.append(UNDECODED)
            continue
        ch = CHARSET[v]
        o = ord(ch)
        if 57344 <= o <= 63743 or ch == '〓':
            out.append(UNDECODED)
        else:
            out.append(ch)
    return ''.join(out)

def run_is_text(cmd, ws):
    return cmd in INLINE_CMDS
TEXT_PUNCT = set('\u3000、。「」『』（）【】！？：；…‥・ー～，．‘’“”〔〕')

def _is_text_ch(ch):
    o = ord(ch)
    if 12353 <= o <= 12538 or 19968 <= o <= 40959:
        return True
    if 65296 <= o <= 65370 or 65 <= o <= 122:
        return True
    return ch in TEXT_PUNCT

def _strip_symbols(s):
    """剥离行首的脚本参数符号（选项 ID / 头像标记等 gaiji），保留正文。"""
    i = 0
    while i < len(s):
        if s.startswith(UNDECODED, i) or not _is_text_ch(s[i]):
            i += len(UNDECODED) if s.startswith(UNDECODED, i) else 1
        else:
            break
    return s[i:].strip()

def extract_entry(d):
    n = len(CHARSET)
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
            elif run_is_text(cmd, ws):
                cur.append(words_to_text(ws))
    if cur is not None:
        boxes.append(cur)
    res = []
    import re
    for lines in boxes:
        s = ''.join([lines[0]] + [x.lstrip('\u3000') for x in lines[1:]])
        s = s.replace(RUBY_MARK, '').strip()
        s = _strip_symbols(s)
        while s.endswith(UNDECODED):
            s = s[:-len(UNDECODED)].rstrip()
        if re.fullmatch('.{1,4}\\uff1a', s):
            continue
        if s in (NAME_SUB[65510] + NAME_SUB[65511], NAME_SUB[65510], NAME_SUB[65511]):
            continue
        if UNDECODED * 3 in s:
            continue
        if re.search('^[\\u30fb\\uff1d\\u3011]|\\u25bc|[\\u309b\\u2261\\u2266\\u2267\\u221e\\u2234\\u2642\\uffe2\\u266d\\u2208]', s):
            continue
        if UNDECODED + UNDECODED in s and (not any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' for c in s))):
            continue
        if UNDECODED in s and sum((1 for c in s if 'ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ')) <= 1:
            continue
        if len(s) <= 6 and any((c in s for c in '≠∋¶∧∀∇⊃∈∽∩∪℃′″∑√')):
            continue
        if len(s) <= 4 and s[:1] in '。、，．·' and (not any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' for c in s))):
            continue
        if len(s) <= 4 and any((8448 <= ord(c) <= 9215 or 9312 <= ord(c) <= 9471 or 9632 <= ord(c) <= 10175 or (11776 <= ord(c) <= 11903) for c in s)):
            continue
        body = s.replace(UNDECODED, '').replace('\u3000', '')
        if body and sum((1 for c in body if _is_text_ch(c))) < len(body) * 0.5:
            continue
        if len(s) >= 2 and _has_content(s):
            for _a, _b in RENAME.items():
                s = s.replace(_a, _b)
            res.append(s)
    return res

def _has_content(s):
    for ch in s:
        if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or '０' <= ch <= 'ｚ' or ('A' <= ch <= 'z') or ('〔' <= ch <= '〕'):
            return True
    return False

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    c = CPK(src)
    entries = sorted([e for e in c.entries if e['name'].isdigit() and e['name'] != '1178'], key=lambda e: int(e['name']))
    all_lines = []
    for e in entries:
        all_lines.extend(extract_entry(c.raw(e)))
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(all_lines) + '\n')
    print('entries', len(entries), 'lines', len(all_lines), '->', dst)
if __name__ == '__main__':
    main()
