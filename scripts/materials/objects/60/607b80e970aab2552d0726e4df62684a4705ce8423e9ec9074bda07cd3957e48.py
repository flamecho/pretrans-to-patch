# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[JP]Recall (KiriKiri / DropWave OTag 加扰 .ks) 全文本提取器。

流程：
  1. xp3.py 解 XP3 取 .ks（已解 zlib）→ 仍是 OTag 加扰流
  2. OTag 解扰（header `FE FE <mode> FF FE`；mode 1 = 每个 UTF-16LE 单元相邻比特互换，可逆）
  3. 解码 UTF-16LE → 标准 KAG3 脚本
  4. KAG 解析：box 以 [p]/[e]/[er]/[ct]/[cm] 为页界（一次点击＝一个文本框）；
     [r]/[l]=框内换行(不点击)⇒合并；[waitclick]=框内真点击⇒多段(双版)；
     [name]=独立名字窗(剔除)；[iscript]…[endscript] 为 TJS 代码(剔除)；
     [link]…[endlink] / [choice]=选项；[locate](x=/y= 定位文本，如合成一覧表逐行)⇒独立成行。
  5. 输出：每框＝一行（框内 [r]/[l] 换行已合并）；框内 [waitclick] 多段＝双版（各段行，不附合并行）；
     [locate] 定位文本独立成行。单框＝一行。

用法：python tools/recall_extract.py
"""
import sys, os, re, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xp3 import XP3
XP3_PATH = __import__('os').environ.get('PRETRANS_PATH_5844708570F7', 'input/data.xp3')
OUT = __import__('os').environ.get('PRETRANS_PATH_C1EDFE0163D1', 'input/[JP]Recall.txt')

def descramble(data: bytes) -> bytes:
    out = bytearray(data)
    n = len(out) // 2 * 2
    mode = out[2] if len(out) >= 3 and out[0:2] == b'\xfe\xfe' else None
    if mode == 1:
        for i in range(0, n, 2):
            c = out[i] | out[i + 1] << 8
            c = (c & 43690) >> 1 | (c & 21845) << 1
            out[i] = c & 255
            out[i + 1] = c >> 8 & 255
        return bytes(out[5:])
    return data

def read_ks(xp3, name):
    b = xp3.read(name)
    if b[:2] != b'\xfe\xfe':
        return b.decode('utf-16-le', 'replace')
    d = descramble(b)
    return d.decode('utf-16-le', 'replace')
TAG = re.compile('\\[([^\\[\\]\\r\\n]{0,200})\\]')
PAGE_BREAK = {'p', 'np', 'e', 'er', 'ct', 'cm', 'pe', 'ple', 'clear'}
SEG_BREAK = {'waitclick', 'locate'}
NOCLICK_NL = {'l', 'r'}
NAME_TAG = {'name', 'namelay'}
SCRIPT = {'iscript'}
DISP_TAGS = ('e', 'p', 'er', 'ct', 'cm', 'pe', 'ple', 'clear', 'r', 'waitclick', 'link', 'l', 'select', 'button')

def split_tags(s):
    out, i, n = ([], 0, len(s))
    buf = ''
    while i < n:
        c = s[i]
        if c != '[':
            buf += c
            i += 1
            continue
        j, depth = (i, 0)
        while j < n:
            if s[j] == '[':
                depth += 1
            elif s[j] == ']':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            k = s.find('[', i + 1)
            i = k if k != -1 else n
            continue
        if buf:
            out.append(('text', buf))
            buf = ''
        inner = s[i + 1:j]
        m = re.match('([^\\[\\]\\s=]+)', inner)
        out.append(('tag', m.group(1) if m else '', inner))
        i = j + 1
    if buf:
        out.append(('text', buf))
    return out

def clean_text(t):
    t = t.replace('\\', '')
    t = t.replace('\r', '').replace('\n', '')
    t = t.lstrip('\u3000')
    return t

def parse_kag(text):
    """返回 (boxes, opts)。boxes = [[seg, seg, ...], ...]，单框多段即一框多次点击。

    页面/段界语义（已用正常剧本 EDカオス.ks 验证：[e]=379 页界、[r]=288 段界）：
      - PAGE_BREAK([p]/[e]/[er]/[ct]/[cm]/[pe]/[ple]/[clear]) = 文本框(页)界，flush 一框
      - SEG_BREAK([r]/[waitclick]) = 一次点击=一段，框内换行（同框多次点击）
      - NOCLICK_NL([l]) = 框内无点击换行，并入当前段
      - NAME_TAG([name]/[namelay]) = 独立名字窗，剔除（本作全为属性式 [name t=...]，不漏名）
      - [link]…[endlink] = 导航链接，内部文本进 opts（选项）
      - [choice a=/b=/c=/d=] = 玩家选择，a/b/c/d 属性文本进 opts
      - [ch text="…"] = 条件内联词，作为内联文本并入当前段
      - [iscript]…[endscript] = TJS 代码，剔除
    关键：文件末尾若仍累积未 flush 的段（战斗/会话池文件以 [r] 为主、无收尾页界），
          必须补 flush_box()，否则末尾一大段对话会整体丢失。
    """
    boxes, opts = ([], [])
    segs, cur = ([], [])
    in_script = False
    in_link = False

    def flush_seg():
        if cur:
            segs.append(''.join(cur))
            cur.clear()

    def flush_box():
        flush_seg()
        if segs:
            boxes.append(list(segs))
        segs.clear()
    for raw in text.split('\n'):
        line = raw.rstrip('\r')
        s = line.strip()
        if in_script:
            if 'endscript' in s.lower():
                in_script = False
            continue
        if not s or s.startswith(('*', ';')):
            continue
        if s.lower().startswith(('@iscript', '[iscript')):
            in_script = True
            continue
        if s.startswith('@'):
            line = '[' + s[1:].strip() + ']'
        for tok in split_tags(line):
            if tok[0] == 'text':
                t = clean_text(tok[1])
                if not t.strip():
                    continue
                if in_link:
                    opts.append(t)
                else:
                    cur.append(t)
            else:
                name = tok[1]
                if name in NAME_TAG:
                    continue
                if name == 'link':
                    in_link = True
                elif name == 'endlink':
                    in_link = False
                elif name == 'ch':
                    m = re.search('text\\s*=\\s*"([^"]*)"', tok[2])
                    if m and m.group(1).strip():
                        cur.append(m.group(1).strip())
                elif name == 'choice':
                    for k in ('a', 'b', 'c', 'd'):
                        m = re.search(k + "\\s*=\\s*'([^']*)'", tok[2])
                        if not m:
                            m = re.search(k + '\\s*=\\s*"([^"]*)"', tok[2])
                        if m and m.group(1).strip():
                            opts.append(m.group(1).strip())
                elif name in PAGE_BREAK:
                    flush_box()
                elif name in SEG_BREAK:
                    if not in_link:
                        flush_seg()
                elif name in NOCLICK_NL:
                    pass
    flush_box()
    return (boxes, opts)

def main():
    xp3 = XP3(XP3_PATH)
    ks = [n for n in xp3.files if n.lower().endswith('.ks')]
    ks.sort()
    boxes_all, opts_all = ([], [])
    stats = dict(ks=0, boxes=0, dual_boxes=0, segs=0, opts=0, chars=0)
    for name in ks:
        text = read_ks(xp3, name)
        if not text.strip():
            continue
        if not any(('[' + t + ']' in text for t in DISP_TAGS)):
            continue
        stats['ks'] += 1
        boxes, opts = parse_kag(text)
        boxes_all.extend(boxes)
        opts_all.extend(opts)
        stats['boxes'] += len(boxes)
        stats['opts'] += len(opts)
        for b in boxes:
            stats['segs'] += len(b)
            if len(b) >= 2:
                stats['dual_boxes'] += 1
            for seg in b:
                stats['chars'] += len(seg)
    lines = []
    for b in boxes_all:
        segs = [s for s in b if s.strip()]
        if not segs:
            continue
        for s in segs:
            lines.append(s)
    for o in opts_all:
        if o not in lines:
            lines.append(o)
    out = '\ufeff' + '\n'.join(lines) + '\n'
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out)
    print('ks files parsed :', stats['ks'])
    print('boxes (pages)   :', stats['boxes'])
    print('  dual boxes    :', stats['dual_boxes'])
    print('segments total  :', stats['segs'])
    print('options         :', stats['opts'])
    print('chars (text)    :', stats['chars'])
    print('output lines    :', len(lines))
    print('->', OUT)
if __name__ == '__main__':
    main()
