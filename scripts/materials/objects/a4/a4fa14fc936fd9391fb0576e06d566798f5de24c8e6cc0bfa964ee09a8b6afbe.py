# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Vamwolf Cross† (PSV PCSG00467, D3P 系) —— sc.cpk → 全文本。

与 プリンス・オブ・ストライド 同族（CRI CPK + 自建字符集 + 自建位图字体），
但命令分配**不同**（逐作核）：

  FFF0 <plate> [FFE6 <NAME>]   说话人名牌（丢弃；plate 为名牌 id/装饰码）
  FFFF (空)                    文本框开始（＝一次点击）
  FFFF <payload>               选项（连续 FFFF 链；首条无前缀，其余 `\u3000`+样式符 2 码）
  FF95 <maxlen><nlines><x> <TEXT>   正文（**固定 3 码前缀**）
  FFFE <TEXT>                  框内换行（合并；去行首全角空格）
  FFFB                         框结束
  FFE6 / FFE7                  主角 姓 / 名 宏（正文内联）→ 填默认名；名牌内则属名牌
  其余 FFxx / 装饰                     丢弃

条目录入：0x2000 B 头 + u16 LE 码流，尾 16 B 哈希。
基础字符集 = `stormlover_charset.CHARSET`（cp932 原序剔 4 组）；二级区逐作独立。
"""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
import os
import re
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cpk import CPK
from _lib.stormlover_charset import CHARSET
HDR = 8192
LEVEL2_START = 3456
CTRL = 65024
SPECIAL = {3459: '隔', 3460: '動', 3461: '傲', 3463: '刹', 3464: '呟', 3465: '呻', 3466: '咄', 3467: '咥', 3468: '唸', 3469: '喘', 3470: '喉', 3471: '嗅', 3472: '嗟', 3473: '嗜', 3474: '責', 3475: '囁', 3476: '囮', 3477: '垢', 3478: '埒', 3479: '塹', 3480: '墟', 3481: '奢', 3482: '媚', 3483: '孕', 3484: '寥', 3485: '屓', 3486: '峙', 3487: '赦', 3488: '彷', 3489: '徨', 3490: '恍', 3491: '悍', 3492: '悸', 3493: '愕', 3495: '憑', 3496: '憫', 3497: '後', 3498: '戮', 3499: '拗', 3500: '掟', 3501: '呑', 3502: '揶', 3503: '揄', 3504: '攣', 3505: '朦', 3506: '朧', 3507: '棍', 3508: '欒', 3509: '騒', 3510: '殲', 3511: '洒', 3512: '淹', 3513: '漿', 3514: '炙', 3515: '炒', 3516: '煌', 3517: '爛', 3518: '陛', 3519: '獰', 3520: '珀', 3521: '琥', 3522: '璧', 3523: '甦', 3524: '疇', 3525: '疼', 3526: '痒', 3527: '痙', 3528: '痣', 3529: '痺', 3530: '癪', 3531: '皺', 3532: '眈', 3533: '眩', 3534: '眷', 3535: '睨', 3536: '瞑', 3537: '礫', 3538: '祟', 3539: '悪', 3540: '籠', 3541: '絆', 3542: '綺', 3543: '罠', 3544: '羞', 3545: '翡', 3546: '傾', 3547: '腑', 3548: '舐', 3549: '苺', 3550: '蕁', 3551: '蓄', 3552: '藪', 3554: '蜃', 3555: '褄', 3556: '訝', 3557: '錆', 3558: '贅', 3559: '贔', 3560: '敗', 3561: '軋', 3562: '轢', 3564: '淋', 3565: '邁', 3567: '隕', 3568: '頷', 3569: '颯', 3570: '毒', 3571: '拐', 3572: '麩'}
NAME_SUB = {65510: '白河', 65511: 'セリ'}
UNDECODED = '〓'
EXCLUDE = {'0156'}
C_NAME, C_BOX, C_BR, C_SEP = (65520, 65535, 65534, 65531)
C_SUR, C_GIV = (65510, 65511)
TEXT_PUNCT = set('\u3000、。「」『』（）【】！？：；…‥・ー～，．‘’“”〔〕─━│┃')

def dec_run(run):
    out = []
    for v in run:
        if v in SPECIAL:
            out.append(SPECIAL[v])
            continue
        if 0 <= v < len(CHARSET):
            out.append(CHARSET[v])
        elif v >= CTRL or v >= LEVEL2_START:
            continue
    return ''.join(out)

def toks(d):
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

def _is_text_ch(ch):
    o = ord(ch)
    if 12353 <= o <= 12538 or 19968 <= o <= 40959 or o == 12293:
        return True
    if 65296 <= o <= 65370 or 65 <= o <= 122 or 48 <= o <= 57:
        return True
    return ch in TEXT_PUNCT and ch != '\u3000'

def strip_opt(s):
    """选项 run 去前缀：组内首条无前缀；其余恒为「\u3000＋样式符」2 码 → 剥 2。"""
    had_lead = s.startswith('\u3000')
    s = s.lstrip('\u3000')
    if had_lead and s:
        s = s[1:]
    return s.strip()

def clean(s):
    s = s.replace('\u3000', ' ')
    return s

def extract_entry(d, opts_out, opt_lines=None):
    lines = []
    T = toks(d)
    start = 0
    while start < len(T) and T[start][0] != C_NAME:
        start += 1
    if start >= len(T):
        return lines
    cur = None
    in_name = False
    i = start
    n = len(T)
    prev_macro = False
    while i < n:
        cm, run = T[i]
        if cm == C_NAME:
            in_name = True
            i += 1
            continue
        if cm in (C_SUR, C_GIV):
            prev = T[i - 1][0] if i > 0 else -1
            ok = not in_name and cur is not None and (prev in (65429, C_BR) or prev_macro)
            if ok:
                cur += NAME_SUB[cm] + dec_run(run)
            prev_macro = ok
            i += 1
            continue
        prev_macro = False
        if cm == C_BOX:
            if in_name:
                in_name = False
            if not run:
                if cur is not None:
                    lines.append(cur)
                cur = ''
                i += 1
                continue
            j = i
            chain = []
            while j < n and T[j][0] == C_BOX and T[j][1]:
                chain.append(dec_run(T[j][1]))
                j += 1
            if len(chain) >= 1:
                texts = [strip_opt(x) for x in chain]
                texts = [t for t in texts if t and re.search('[ぁ-ゖァ-ヺ一-龥0-9Ａ-Ｚａ-ｚ]', t)]
                texts = [t for t in texts if t.count('\u3000') < 6 and ' ' == ' ']
                if texts and (not any((_is_sys(t) for t in texts))) and (not any((_is_sys_opt(t) for t in texts))):
                    if cur is not None and cur.strip():
                        lines.append(cur)
                    cur = None
                    for t in texts:
                        lines.append(t)
                        opts_out.append(1)
                        if opt_lines is not None:
                            opt_lines.append(t)
                    i = j
                    continue
            i = j if j > i else i + 1
            continue
        if cm == 65429:
            txt = dec_run(run[3:]) if len(run) > 3 else ''
            if cur is None:
                cur = ''
            cur += txt
            i += 1
            continue
        if cm == C_BR:
            txt = dec_run(run).lstrip('\u3000')
            if cur is not None:
                cur += txt
            i += 1
            continue
        if cm == C_SEP:
            if cur is not None and cur.strip():
                lines.append(cur)
            cur = None
            in_name = False
            i += 1
            continue
        i += 1
    if cur is not None and cur.strip():
        lines.append(cur)
    return lines
SYS_LINES = set()
SYS_RE = [re.compile('^ばばば')]
SYS_OPT_RE = [re.compile('^次へ$'), re.compile('^前に戻る$'), re.compile('^指名に進む$'), re.compile('に質問する$'), re.compile('^あなたの役職は？$')]
FIX_LINES = _PretransRequiredProfile('PRETRANS_PROFILE_9DDC3A8CF29F')

def _is_sys_opt(s):
    return any((rx.match(s) for rx in SYS_OPT_RE))

def _is_sys(s):
    if s in SYS_LINES:
        return True
    return any((rx.match(s) for rx in SYS_RE))

def filter_lines(lines):
    res = []
    for s in lines:
        s = s.strip()
        if not s:
            continue
        if _is_sys(s):
            continue
        s = FIX_LINES.get(s, s)
        if not re.search('[ぁ-ゖァ-ヺ一-龥0-9Ａ-Ｚａ-ｚ]', s):
            continue
        res.append(s)
    return res

def fold_repeats(lines):
    out = []
    i = 0
    n = len(lines)
    while i < n:
        done = False
        maxk = min((n - i) // 2, 120)
        for k in range(maxk, 0, -1):
            if lines[i:i + k] == lines[i + k:i + 2 * k]:
                out.extend(lines[i:i + k])
                i += 2 * k
                done = True
                break
        if not done:
            out.append(lines[i])
            i += 1
    return out

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    optdst = sys.argv[3] if len(sys.argv) > 3 else None
    c = CPK(src)
    entries = sorted([e for e in c.entries if e['name'] and e['name'].isdigit()], key=lambda e: int(e['name']))
    all_lines = []
    options = []
    opt_lines = []
    for e in entries:
        if e['name'] in EXCLUDE:
            continue
        raw = c.raw(e)
        d = raw[HDR:-16] if len(raw) > HDR + 16 else raw[HDR:]
        all_lines.extend(filter_lines(extract_entry(d, options, opt_lines)))
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(all_lines))
        f.write('\n')
    if optdst:
        with open((optdost := optdst), 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join(opt_lines))
            f.write('\n')
    print('entries %d  lines %d (选项 %d) -> %s' % (len(entries), len(all_lines), len(options), dst))
if __name__ == '__main__':
    main()
