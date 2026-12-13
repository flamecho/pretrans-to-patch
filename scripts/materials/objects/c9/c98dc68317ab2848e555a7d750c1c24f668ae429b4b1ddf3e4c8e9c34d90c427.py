# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""NScripter（nscript.dat，整文件 XOR <key>）-> 「双版对照」全文本

用法: python tools/ns_dual.py <nscript.dat> <out.txt> [xor_key=0x84]

口径（skill references/S6-lines-dual.md）:
- A 类 = `\\`（改行＋等待，清框/换页）        -> 框界
- B 类 = `@`（等待点击，文字原地续写不清框）  -> 框内段界
- 行末不带 @/\\ 的文本行 = 同框软换行        -> 直接拼接
- 框内 ≥2 段 => 先列各段，再列合并行（A,B,C,ABC）；单段框只列一次
- `textclear` / 新 `*label`（缓冲非空）=> 隐式框界
- 选项（csel/select）各占一行、按出现顺序，前后先结算当前框
- 名札走 lsp 文本精灵，不进正文流 => 无前缀可去
- 不再以「引号未闭合」为由合并（跨段引号是原文写法）
- `--blank-seg`：把同一屏内「连续 ≥2 个 `br`（空行）」当**段界**（不切框）⇒
  作者用空行做段落停顿时，该屏也出双版（A / B / AB）。默认关闭（`br` 一律合并）。
"""
import sys, re
CMD = re.compile('^[!A-Za-z_/]')
SPRITE_TIME = re.compile('![sd]\\d+')
COLOR = re.compile('#\\$?[0-9A-Fa-f]{6}')
INLINE_CMD = re.compile(':[A-Za-z_][A-Za-z0-9_]*(?:\\s[^:」』]*)?:')
RUBY = re.compile('\\(([^()/\\s]{1,10})/([^()/\\s]{1,20})\\)')
PURE_ASCII = re.compile('[A-Za-z0-9_/,\\.\\-\\s"\\\']+')
OPTLN = re.compile('^"([^"]*)"\\s*,\\s*\\*')
SPRITE_TXT = re.compile('":s[^";]*;#(?:[0-9a-fA-F]{6})?([^"]*)"')

def decode(path, key=132):
    d = open(path, 'rb').read()
    return bytes((b ^ key for b in d)).decode('cp932', 'replace')

def tidy(s):
    s = SPRITE_TIME.sub('', s)
    s = COLOR.sub('', s)
    s = RUBY.sub('\\1', s)
    s = s.replace('\u3000\u3000', '\u3000').strip()
    return s

def extract(t, start_label=None, exclude=(), blank_seg=False, text_sprite=False, split_quotes=False):
    frames = []
    opts = []
    segs, seg = ([], '')
    started = not start_label
    skip = False
    n_cmd = n_soft = br_run = 0
    pend_csel = False
    sprites = []

    def close_seg():
        nonlocal seg
        s = tidy(seg)
        seg = ''
        if s:
            segs.append(s)

    def close_frame():
        nonlocal segs
        close_seg()
        if segs:
            frames.append(segs)
        segs = []

    def flush_sprites():
        """同一屏的文字スプライト收成一框（同屏多行 ⇒ 合并，与框内换行同口径）"""
        nonlocal sprites
        if sprites:
            close_seg()
            segs.append(''.join(sprites))
            close_frame()
            sprites = []
    for raw in t.split('\n'):
        s = raw.strip()
        if not s:
            continue
        if pend_csel:
            m = OPTLN.match(s)
            if m:
                t2 = tidy(m.group(1).replace('\\', ''))
                if t2:
                    opts.append((len(frames), t2))
                n_cmd += 1
                continue
            pend_csel = False
        if s.startswith('*'):
            flush_sprites()
            close_frame()
            name = s.split(';')[0].strip().split('|')[0].lstrip('*')
            skip = name in exclude
            if start_label and name == start_label:
                started = True
            continue
        if s.startswith(';') or s.startswith('~'):
            continue
        if not started or skip:
            continue
        if s.startswith('csel') or re.match('^select\\s', s):
            flush_sprites()
            close_frame()
            body = s[s.find(' '):] if ' ' in s else ''
            found = re.findall('"([^"]*)"', body)
            for m in found:
                m = tidy(m.replace('\\', ''))
                if m:
                    opts.append((len(frames), m))
            if not found:
                pend_csel = True
            n_cmd += 1
            continue
        if s.startswith(':') or CMD.match(s):
            n_cmd += 1
            k = s.split()[0]
            if text_sprite and k in ('lsp', 'lsph', 'spbtn'):
                m = SPRITE_TXT.search(s)
                if m:
                    sprites.append(m.group(1))
                    continue
                flush_sprites()
            elif k in ('csp', 'vsp', 'textclear', 'cl', 'clear', 'bg', 'bd', 'print'):
                if k in ('csp', 'vsp', 'textclear', 'cl', 'clear'):
                    flush_sprites()
            if k in ('textclear', 'cl', 'clear'):
                close_frame()
            elif k == 'br':
                br_run += 1
                if blank_seg and br_run >= 2:
                    close_seg()
            continue
        if ';' in s:
            s = s.split(';', 1)[0].strip()
            if not s:
                continue
        flush_sprites()
        for piece in re.split('([@\\\\])', s):
            if piece in ('@', '\\'):
                if piece == '@':
                    close_seg()
                else:
                    close_frame()
                br_run = 0
                continue
            body = piece
            if not body:
                continue
            body = INLINE_CMD.sub('', body)
            body = body.strip()
            if not body:
                continue
            if CMD.match(body) or body in ('"', "'"):
                close_seg()
                continue
            if PURE_ASCII.fullmatch(body):
                close_seg()
                continue
            if split_quotes and seg and body.startswith('「') and seg.rstrip().endswith('」'):
                close_seg()
            if seg:
                if body[0] == '\u3000':
                    body = body.lstrip('\u3000')
                seg += body
                n_soft += 1
            else:
                seg = body
            br_run = 0
    close_frame()
    return (frames, opts, n_cmd, n_soft)

def render(frames, opts):
    out = []
    by_pos = {}
    for pos, txt in opts:
        by_pos.setdefault(pos, []).append(txt)
    for i, segs in enumerate(frames):
        out.extend(by_pos.get(i, []))
        if len(segs) == 1:
            out.append(segs[0])
        else:
            out.extend(segs)
            out.append(''.join(segs))
    out.extend(by_pos.get(len(frames), []))
    return out
if __name__ == '__main__':
    src, dst = (sys.argv[1], sys.argv[2])
    key = int(sys.argv[3], 0) if len(sys.argv) > 3 else 132
    excl = set()
    blank_seg = False
    text_sprite = False
    split_quotes = False
    for a in sys.argv[4:]:
        if a.startswith('--exclude'):
            v = a.split('=', 1)[1] if '=' in a else ''
            excl |= {x.strip() for x in v.split(',') if x.strip()}
        elif a == '--blank-seg':
            blank_seg = True
        elif a == '--split-quotes':
            split_quotes = True
        elif a == '--text-sprite':
            text_sprite = True
    frames, opts, nc, ns = extract(decode(src, key), exclude=excl, blank_seg=blank_seg, text_sprite=text_sprite, split_quotes=split_quotes)
    lines = render(frames, opts)
    multi = sum((1 for f in frames if len(f) > 1))
    click = sum((len(f) for f in frames)) + len(opts)
    print('frames=%d segments=%d multi=%d opts=%d 点击版=%d 页版=%d 对照版=%d soft=%d cmd=%d excluded=%s' % (len(frames), sum((len(f) for f in frames)), multi, len(opts), click, len(frames) + len(opts), len(lines), ns, nc, ','.join(sorted(excl)) or '-'), file=sys.stderr)
    open(dst, 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(lines) + '\n')
