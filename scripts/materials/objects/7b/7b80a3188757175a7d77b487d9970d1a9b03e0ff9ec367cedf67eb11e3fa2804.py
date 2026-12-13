# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import re, glob, os, sys
SCN = __import__('os').environ.get('PRETRANS_PATH_C1EC0C595863', 'work')
OUT = __import__('os').environ.get('PRETRANS_PATH_017E7D2702B7', 'input/[JP]PSYCHIC ECLIPSE-サイキックイクリプス-.txt')
ORPHANS = {'000_debug.ks', 'first.ks', 'make.ks', 'scenemihon.ks', 'special_tee.ks', 'special_teee.ks', 'special_teeee.ks', 'backlog.ks', 'config.ks', 'config.BK', 'extra_cg.ks', 'extra_scene.ks', 'replay.ks', 'title.ks', 'tyrano.ks', '_preview.ks'}
MENU_PREFIX = ('in_', 'prof_', 'special')
CLEAR = {'cm', 'ct', 'er'}
SEG_END = {'l'}
PAGE_END = {'p'}
TAG_RE = re.compile('\\[([a-zA-Z_][a-zA-Z_0-9]*)')

def read_ks(fp):
    data = open(fp, 'rb').read()
    try:
        return (data.decode('utf-8'), 'utf-8')
    except UnicodeDecodeError:
        return (data.decode('cp932'), 'cp932')

def process(fp):
    text, enc = read_ks(fp)
    pages = []
    seg = []
    page = []
    in_script = False
    in_comment = False
    pending_discard = 0

    def flush_seg():
        s = ''.join(seg)
        seg.clear()
        page.append(s)

    def flush_page():
        if page:
            pages.append(page[:])
        page.clear()
    for lineno, ln in enumerate(text.split('\n'), 1):
        s = ln.strip()
        if in_script:
            if TAG_RE.match('[' + s) if s.startswith('[') else False:
                pass
            if 'endscript' in s and s.startswith('['):
                in_script = False
            continue
        if not s:
            continue
        c0 = s[0]
        if in_comment:
            if s == '*/':
                in_comment = False
            continue
        if s == '/*':
            in_comment = True
            continue
        if c0 == ';':
            continue
        if c0 == '*':
            if s.startswith('[s]') or s == 's':
                pass
            continue
        if c0 == '@':
            t = s[1:]
            m = TAG_RE.match('[' + t)
            name = m.group(1) if m else ''
            if name == 'iscript':
                in_script = True
            elif name in SEG_END:
                flush_seg()
            elif name in PAGE_END:
                flush_seg()
                flush_page()
            elif name in CLEAR:
                if seg:
                    pending_discard += 1
                seg.clear()
                page.clear()
            continue
        if c0 == '#':
            continue
        i = 0
        buf = []
        while i < len(s):
            if s[i] == '[':
                m = TAG_RE.match(s, i)
                if m:
                    name = m.group(1)
                    j = s.find(']', m.end())
                    if j < 0:
                        break
                    inner = s[m.end():j]
                    if name == 'iscript':
                        in_script = True
                    elif name in SEG_END:
                        if buf:
                            seg.append(''.join(buf))
                            buf.clear()
                        flush_seg()
                    elif name in PAGE_END or name == 's':
                        if buf:
                            seg.append(''.join(buf))
                            buf.clear()
                        flush_seg()
                        flush_page()
                    elif name in CLEAR:
                        if buf or seg:
                            pending_discard += 1
                            print('DISCARD', os.path.basename(fp), lineno, s[:60], file=sys.stderr)
                        buf.clear()
                        seg.clear()
                        page.clear()
                    i = j + 1
                    continue
            buf.append(s[i])
            i += 1
        if buf:
            seg.append(''.join(buf))
            buf.clear()
    if seg or page:
        flush_seg()
        flush_page()
    return (pages, enc, pending_discard)

def main():
    files = sorted(glob.glob(os.path.join(SCN, '*.ks')))
    files = [f for f in files if os.path.basename(f) not in ORPHANS and (not os.path.basename(f).startswith(MENU_PREFIX))]
    files = [f for f in files if f.endswith('.ks')]
    if os.path.join(SCN, 'scene1.ks') not in files:
        files.append(os.path.join(SCN, 'scene1.ks'))
    files.sort(key=lambda f: (0 if os.path.basename(f) == 'scene1.ks' else 1, os.path.basename(f)))
    out_lines = []
    total_discard = 0
    nfiles = 0
    dual_pages = 0
    single_pages = 0
    for fp in files:
        pages, enc, disc = process(fp)
        total_discard += disc
        nfiles += 1
        for pg in pages:
            segs = [x for x in pg if x.strip()]
            if not segs:
                continue
            if len(segs) == 1:
                out_lines.append(segs[0])
                single_pages += 1
            else:
                out_lines.extend(segs)
                out_lines.append(''.join(segs))
                dual_pages += 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as w:
        w.write('\n'.join(out_lines) + '\n')
    print(f'files={nfiles} pages_single={single_pages} pages_dual={dual_pages} lines={len(out_lines)} discard_at_clear={total_discard}')
if __name__ == '__main__':
    main()
