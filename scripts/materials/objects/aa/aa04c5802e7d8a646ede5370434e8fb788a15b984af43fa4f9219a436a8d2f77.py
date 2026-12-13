# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""CHOICE (KiriKiri KAG) 文本提取 → <caller-supplied output>
行粒度（skill §0 / S6-lines-dual）：
  - 点击指令（经验证自 first.ks.txt 宏定义）：
      [plc] -> [p]  (翻页 + 点击)   ; [lc] -> [l]  (同行换行 + 点击)
      [er]  -> 页结束(无点击)        ; [plc2] -> [awsave] (只是存档, 非点击, 忽略)
  - 一页 = 两次翻页(plc/p/er)之间的文本；页内 [lc]/[l] = 多次点击。
  - 单行版（用户要求拆合并行）：一页内每次点击各占一行，不输出整页合并行。
          即「一次点击 = 一行」纯段行版。
  - 选项：[select]..[links2 target=..]文本[endlink]..[endselect] => 选项各占一行(就地)。
  - 人名宏：[emb exp=f.name3] 等 => 替换为脚本默认值(桜木/花梨/カリン)；主角可改名但仍给默认。
  - 富文本：[ruby text="X"] 仅剥读音(基字保留)；其余命令([]...)全剥。
  - 行内变量替换：[emb exp=VAR] => 字面默认值。
输出：UTF-8 BOM / 纯 LF / 0 CR / 0 U+FFFD。
"""
import os, re, sys, glob
SRC = __import__('os').environ.get('PRETRANS_PATH_B9371E688D23', 'work')
OUT = __import__('os').environ.get('PRETRANS_PATH_1845649FDC38', 'input/CHOICE.txt')
NAME_DEFAULTS = {'name1': '桜木', 'name2': '花梨', 'name3': 'カリン'}
ASSIGN_RE = re.compile('(\\w+\\.\\w+)\\s*=\\s*\'([^\']*)\'|(\\w+\\.\\w+)\\s*=\\s*\\"([^\\"]*)\\"')
EMB_RE = re.compile('\\[emb\\s+exp=("?)([^"\\]]+)\\1\\]')
TAG_RE = re.compile('\\[(?:[^\\[\\]\\"\']|\\"[^\\"]*\\"|\'[^\']*\')*\\]')
ISCRIPT_RE = re.compile('\\[iscript\\].*?\\[endscript\\]', re.S)
AT_RE = re.compile('@[A-Za-z_]\\w*(?:\\s+[A-Za-z_]\\w*=(?:\\"[^\\"]*\\"|\'[^\']*\'|[^\\s\\[\\]@]+))*')
COMMENT_RE = re.compile('^\\s*;')
LABEL_RE = re.compile('^\\s*\\*')

def base(var):
    return var.split('.', 1)[1] if '.' in var else var
_SKIP_NO_DM = re.compile('\\[plc\\]|\\[lc\\]|\\[er\\]|\\[p\\]|\\[l\\]')

def scan_assignments():
    amap = {}
    for path in glob.glob(os.path.join(SRC, '**', '*.ks.txt'), recursive=True):
        try:
            data = open(path, encoding='utf-8').read()
        except Exception:
            continue
        if not _SKIP_NO_DM.search(data):
            continue
        for m in ASSIGN_RE.finditer(data):
            var = m.group(1) or m.group(3)
            lit = m.group(2) if m.group(2) is not None else m.group(4)
            if var and lit is not None:
                amap[base(var)] = lit
    return amap

def resolve_emb(var, amap):
    b = base(var)
    if b in amap and amap[b]:
        return amap[b]
    if b in NAME_DEFAULTS:
        return NAME_DEFAULTS[b]
    return None

def tag_kind(tag):
    t = tag.strip('[]').lstrip()
    name = re.match('(\\w+)', t)
    name = name.group(1).lower() if name else ''
    if name in ('plc', 'p'):
        return 'click_page'
    if name in ('lc', 'l'):
        return 'click_line'
    if name == 'er':
        return 'page_end'
    if name in ('r',):
        return 'soft_break'
    if name in ('link', 'links', 'links2'):
        return 'opt_open'
    if name == 'endlink':
        return 'opt_close'
    if name in ('select', 'select2', 'endselect'):
        return 'select_marker'
    if name in ('emb',):
        return 'emb'
    return 'drop'
DIALOGUE_MARKERS = re.compile('\\[plc\\]|\\[lc\\]|\\[er\\]|\\[p\\]|\\[l\\]')
_JP = re.compile('[ぁ-んァ-ヶ一-龥]')

def is_pure_ui(raw):
    d = ISCRIPT_RE.sub('', raw)
    d = AT_RE.sub('', d)
    d = re.sub('^\\s*;.*$', '', d, flags=re.M)
    d = TAG_RE.sub('', d)
    return not _JP.search(d)
SCENE_LIST_OPT = re.compile('[：:][Ee]\\d+$')
HW_KANA = {'ｯ': 'ッ'}

def process_file(path, amap, out):
    """处理一个 .ks 文件，把提取的行写到 out (list)。返回统计。"""
    stats = dict(pages=0, dual=0, opts=0, lines=0)
    raw = open(path, encoding='utf-8').read()
    if not DIALOGUE_MARKERS.search(raw):
        return stats
    if is_pure_ui(raw):
        return stats
    data = raw
    data = ISCRIPT_RE.sub('', data)
    data = AT_RE.sub('', data)
    phys = data.split('\n')
    logical = []
    buf = ''
    for line in phys:
        if COMMENT_RE.match(line) or LABEL_RE.match(line):
            continue
        if line.rstrip().endswith('\\'):
            buf += line.rstrip()[:-1]
        else:
            buf += line
            logical.append(buf)
            buf = ''
    if buf:
        logical.append(buf)
    page_segs = []
    cur_seg = ''
    in_opt = False
    opt_buf = ''
    in_select = False
    in_nav = False

    def split_speeches(seg):
        parts = re.split('(?<=」)\\s*(?=「)', seg)
        return [p for p in parts if p.strip() != '']

    def flush_page():
        nonlocal page_segs, cur_seg, stats
        if cur_seg:
            page_segs.append(cur_seg)
            cur_seg = ''
        if not page_segs:
            return
        stats['pages'] += 1
        page_lines = []
        for s in page_segs:
            page_lines.extend(split_speeches(s))
        buf = []
        bal = 0

        def flush_speech():
            nonlocal buf, bal
            segs = buf
            buf = []
            bal = 0
            for s in segs:
                out.append(s)
                stats['lines'] += 1
            if len(segs) >= 2:
                out.append(''.join(segs))
                stats['lines'] += 1
                stats['dual'] += 1
        for frag in page_lines:
            buf.append(frag)
            bal += frag.count('「') - frag.count('」')
            if bal <= 0 and '「' in ''.join(buf):
                flush_speech()
        if buf:
            flush_speech()
        page_segs = []

    def push_click():
        nonlocal cur_seg, page_segs
        if cur_seg:
            page_segs.append(cur_seg)
            cur_seg = ''
    for ln in logical:
        pos = 0
        for m in TAG_RE.finditer(ln):
            text = ln[pos:m.start()]
            tag = m.group(0)
            pos = m.end()
            if in_opt:
                opt_buf += text
            elif in_nav:
                pass
            else:
                cur_seg += text
            kind = tag_kind(tag)
            if kind == 'click_page':
                push_click()
                flush_page()
            elif kind == 'click_line':
                push_click()
            elif kind == 'page_end':
                push_click()
                flush_page()
            elif kind == 'soft_break':
                pass
            elif kind == 'opt_open':
                if in_select:
                    in_opt = True
                    opt_buf = ''
                else:
                    in_nav = True
            elif kind == 'opt_close':
                if in_opt:
                    if opt_buf.strip() and (not SCENE_LIST_OPT.search(opt_buf.strip())):
                        out.append(opt_buf.strip())
                        stats['opts'] += 1
                        stats['lines'] += 1
                    in_opt = False
                    opt_buf = ''
                in_nav = False
            elif kind == 'emb':
                mv = EMB_RE.match(tag)
                var = mv.group(2) if mv else ''
                val = resolve_emb(var, amap)
                if val is None:
                    val = '〔未解析:%s〕' % var
                if in_opt:
                    opt_buf += val
                elif in_nav:
                    pass
                else:
                    cur_seg += val
            elif kind == 'select_marker':
                nm = re.match('(\\w+)', tag.strip('[]').lstrip())
                nm = nm.group(1).lower() if nm else ''
                in_select = nm != 'endselect'
            else:
                pass
        tail = ln[pos:]
        if in_opt:
            opt_buf += tail
        elif in_nav:
            pass
        else:
            cur_seg += tail
    push_click()
    flush_page()
    return stats

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    amap = scan_assignments()
    files = glob.glob(os.path.join(SRC, '**', '*.ks.txt'), recursive=True)
    files.sort(key=lambda p: (os.path.basename(p) != 'first.ks.txt', p))
    out = []
    tot = dict(pages=0, dual=0, opts=0, lines=0)
    for f in files:
        s = process_file(f, amap, out)
        for k in tot:
            tot[k] += s[k]
    out = [''.join((HW_KANA.get(c, c) for c in line)) for line in out]
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as g:
        for line in out:
            g.write(line + '\n')
    print('files=%d lines=%d pages=%d options=%d (段行-only, no whole-page merged line)' % (len(files), tot['lines'], tot['pages'], tot['opts']))
    print('wrote', OUT)
if __name__ == '__main__':
    main()
