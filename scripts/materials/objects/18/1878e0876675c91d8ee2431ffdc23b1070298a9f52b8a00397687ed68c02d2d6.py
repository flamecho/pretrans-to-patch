# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import os, re, glob
SCN = __import__('os').environ.get('PRETRANS_PATH_5148D038CFBC', 'work')
OUT = __import__('os').environ.get('PRETRANS_PATH_A546AC3CD3FD', 'input/[JP]powdergray.txt')
BLOCK_RE = re.compile('\\[tb_start_text[^\\]]*\\](.*?)\\[_tb_end_text\\]', re.S)
PAGE_RE = re.compile('\\[p\\b[^\\]]*\\]')
TAG_RE = re.compile('\\[[^\\]]*\\]')
RUBY_BASE = re.compile('\\[ruby[^]]*?base=\\"([^\\"]*)\\"[^]]*?\\]')
RUBY_PLAIN = re.compile('\\[ruby[^]]*?\\]')
LEAK = ('storage=', 'layer=', 'page=', 'visible=', 'vertical=', 'backvisible=', 'left=', 'top=', 'opacity=', 'frame=', 'cond=', 'target=', 'buf=', 'sysbtn', 'exp=', 'edgecolor=', 'face=', 'size=', 'color=', 'method=', 'time=', 'repage=', 'volume=', 'loop=', 'fadein=', 'crossfade=', 'buf=', 'wait=', 'effect=', 'name=')

def clean_page(page):
    page = page.replace('\r', '').replace('\n', '')
    page = RUBY_BASE.sub('\\1', page)
    page = RUBY_PLAIN.sub('', page)
    page = TAG_RE.sub('', page)
    page = re.sub('[ \\t\\u3000]+', ' ', page)
    return page.strip()

def extract_file(path):
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        t = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        t = raw.decode('cp932', errors='ignore')
    lines = []
    for m in BLOCK_RE.finditer(t):
        block = m.group(1)
        for page in PAGE_RE.split(block):
            txt = clean_page(page)
            if not txt:
                continue
            if any((k in txt for k in LEAK)):
                continue
            lines.append(txt)
    return lines

def main():
    files = []
    for root, _, fs in os.walk(SCN):
        for fn in fs:
            if not fn.lower().endswith('.ks'):
                continue
            full = os.path.join(root, fn)
            if os.sep + 'system' + os.sep in full.replace('/', os.sep):
                continue
            files.append(full)
    SKIP = {'config.ks'}
    cand = []
    for fp in files:
        rel = os.path.relpath(fp, SCN)
        if os.path.basename(fp) in SKIP:
            continue
        with open(fp, 'rb') as f:
            if b'tb_start_text' in f.read(200000):
                cand.append(fp)
    cand.sort()
    all_lines = []
    print('%-34s -> lines' % 'file')
    for fp in cand:
        ls = extract_file(fp)
        rel = os.path.relpath(fp, SCN)
        print('%-34s -> %d' % (rel, len(ls)))
        all_lines.extend(ls)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(all_lines) + '\n')
    print('TOTAL %d lines -> %s' % (len(all_lines), OUT))
if __name__ == '__main__':
    main()
