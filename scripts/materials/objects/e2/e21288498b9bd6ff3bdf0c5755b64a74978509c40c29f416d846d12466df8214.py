# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
アンジェリーク トロワ (PS2, SLPM_620.22, 2000 Koei/Ruby Party) 正文＋选项提取

源: ISO 根目录 EMBINS.VVV（9,189,376 B）—— 代码与 rodata 混排的模块镜像，
    正文＝其内的 cp932 NUL 结尾字符串池（0x12f0 起，至 0x8c3504）。

结构结论（2026-10-18 实测）:
  * 一条 NUL 结尾字符串 = 一个 message box = 一次点击
  * 串内 '\\n' = 同一框内的显示行；末尾 '\\n\\n' = 框结束（空行）
  * 选择肢框: 「问题行 + 若干以全角空格(0x8140)开头的选项行」且以单个 '\\n' 结尾
  * 主角名处被拆成「前后两段 + NUL 空位」：空位 1..8 B，下一段以
    。！？、」』） 或 の（前段以 （\u3000、… 结尾时）开头 ⇒ 空位是名字槽，填默认名
  * 无 %s / #GD 之类可见宏

用法:
  python tools/trois_text.py <EMBINS.VVV> <out.txt>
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
import sys
HIRA = re.compile('[ぁ-んァ-ヴ一-龥]')
NAME = 'アンジェリーク'
NAME_NEXT = set('。！？、」』）')
NAME_PREV = set('（\u3000、…「')
PARTICLES = set('のとはがをにもでへやか')
MAXGAP = 16
EXCLUDE = _PretransRequiredProfile('PRETRANS_PROFILE_FB02A8A27FE1')

def islead(b):
    return 129 <= b <= 159 or 224 <= b <= 252

def istrail(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def scan(d):
    """返回 [(start, end, text)]：end 指向终止 NUL"""
    n = len(d)
    out = []
    i = 0
    while i < n:
        if not (islead(d[i]) and i + 1 < n and istrail(d[i + 1])):
            i += 1
            continue
        j = i
        buf = []
        while j < n:
            b = d[j]
            if islead(b) and j + 1 < n and istrail(d[j + 1]):
                buf.append(d[j:j + 2])
                j += 2
            elif b == 10:
                buf.append(b'\n')
                j += 1
            elif 32 <= b < 127:
                buf.append(d[j:j + 1])
                j += 1
            else:
                break
        if j < n and d[j] == 0 and (j > i):
            try:
                t = b''.join(buf).decode('cp932')
            except UnicodeDecodeError:
                t = None
            if t:
                out.append((i, j, t))
                i = j
                continue
        i += 1
    return out

def join_names(recs, d):
    """把被名字槽切断的相邻记录合并（槽内填 NAME），返回 [start, end, text, merged]"""
    out = []
    nslot = 0
    last_pfx = None
    for start, end, t in recs:
        if out:
            pend, pt, pm = (out[-1][1], out[-1][2], out[-1][3])
            gap = start - pend
            nxt = t[:1]
            filler = d[pend:start]
            named = nxt in NAME_NEXT or (nxt in PARTICLES and pt and (pt[-1] in '\u3000（'))
            if 0 < gap <= MAXGAP and set(filler) <= {0, 10} and named and (not pm):
                last_pfx = pt
                out[-1][1] = end
                out[-1][2] = pt + NAME + t
                out[-1][3] = True
                nslot += 1
                continue
            if last_pfx is not None and nxt in NAME_NEXT and (0 < gap <= MAXGAP) and (set(filler) <= {0}):
                out.append([start, end, last_pfx + NAME + t, True])
                continue
            frag = bool(pt) and '）' in t and (pt.count('（') > pt.count('）'))
            if 0 < gap <= MAXGAP and set(filler) <= {0, 10} and frag and (not pm):
                out[-1][1] = end
                out[-1][2] = pt + t
                out[-1][3] = True
                continue
        if t[:1] not in NAME_NEXT:
            last_pfx = None
        out.append([start, end, t, False])
    return (out, nslot)

def is_choice_para(t):
    """特例（全篇 1 例）：双换行结尾，且 ≥2 条缩进行以「）」收尾 ⇒ 带括注的选项块。
    选项行会软换行，故按「以 ）收尾」判定一条选项的结束。"""
    if not t.endswith('\n\n'):
        return False
    L = [x for x in t[:-1].split('\n') if x]
    if not 3 <= len(L) <= 6:
        return False
    if not all((x.startswith('\u3000') for x in L[1:])):
        return False
    return sum((1 for x in L[1:] if x.rstrip().endswith('）'))) >= 2

def is_choice(t):
    """问题行 + 全角空格开头的选项行。
    - 单换行结尾：≥3 行即算（实测 3,213 块）
    - 双换行结尾：★ 只有「首行是完整问句/心声（以 ？…。 收尾）+ 2-3 条短选项」才算；
      否则是「一行长文被折成 3 行」的普通叙述（实测 180 例都是这种，别拆）
    """
    if not t.endswith('\n'):
        return False
    lines = t[:-1].split('\n')
    body = [x for x in lines[1:] if x]
    if len(body) < 2:
        return False
    if not all((x.startswith('\u3000') for x in body)):
        return False
    if t.endswith('\n\n'):
        if lines[0].lstrip().startswith(('「', '『')):
            return False
        return len(body) <= 3 and lines[0].rstrip().endswith(('？', '…', '。'))
    return 3 <= len(lines) <= 6

def fix_pairs(lines, maxlen=400):
    """括号/引号跨框：多开的并入下一行，多闭的并入上一行（引号配对＝行粒度探针）
    设长度上限，避免无配对行无限吞并"""
    pairs = [('「', '」')]
    for _ in range(200):
        changed = False
        i = 0
        while i < len(lines):
            hit = False
            for op, cl in pairs:
                dlt = lines[i].count(op) - lines[i].count(cl)
                if dlt > 0 and i + 1 < len(lines) and (cl in lines[i + 1]) and (len(lines[i]) + len(lines[i + 1]) <= maxlen):
                    lines[i] += lines[i + 1]
                    del lines[i + 1]
                    changed = hit = True
                    break
                if dlt < 0 and i > 0 and (op in lines[i - 1]) and (len(lines[i]) + len(lines[i - 1]) <= maxlen):
                    lines[i - 1] += lines[i]
                    del lines[i]
                    changed = hit = True
                    break
            if not hit:
                i += 1
        if not changed:
            break
    return lines

def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    d = open(src, 'rb').read()
    raw = scan(d)
    merged_recs, nslot = join_names(raw, d)
    recs = [r for r in merged_recs if len(HIRA.findall(r[2])) >= 2 and len(r[2]) >= 4]
    lines = []
    nch = 0
    for _s, _e, t, _m in recs:
        t = t.replace('\r', '')
        if is_choice_para(t):
            nch += 1
            L = [x for x in t[:-1].split('\n') if x]
            head = L[0].strip('\u3000 ')
            outs = [head] if head else []
            buf = ''
            for x in L[1:]:
                buf += x.strip('\u3000 ')
                if buf.endswith('）'):
                    outs.append(buf)
                    buf = ''
            if buf:
                outs.append(buf)
        elif is_choice(t):
            nch += 1
            body = [x for x in t[:-1].split('\n') if x]
            head = body[0].strip('\u3000 ')
            idx = 1
            while idx < len(body) and head.count('（') > head.count('）'):
                head += body[idx].strip('\u3000 ')
                idx += 1
            outs = [head] if head else []
            outs += [o.strip('\u3000 ') for o in body[idx:] if o.strip('\u3000 ')]
        else:
            merged = ''.join((x.strip() for x in t.split('\n'))).strip()
            outs = [merged] if merged else []
        for x in outs:
            if x in EXCLUDE:
                continue
            lines.append(x)
    lines = fix_pairs(lines)
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        for x in lines:
            fp.write(x + '\n')
    print('records=%d slots=%d choices=%d lines=%d -> %s' % (len(recs), nslot, nch, len(lines), dst))
if __name__ == '__main__':
    main()
