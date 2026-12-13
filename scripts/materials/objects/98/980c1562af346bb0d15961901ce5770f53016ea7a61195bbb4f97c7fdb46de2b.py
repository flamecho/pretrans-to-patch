"""NScripter (nscript.dat, 整文件 XOR 0x84) -> 「一次点击 = 一行」全文本

用法: python extract_ns.py <nscript.dat> <out.txt> [start_label]
- @ / \\ 均为「等待点击」；行内、行末同样处理
- 同一发言引号跨多次点击 => 合并（引号配对为验收探针）
- 无尾随换行标记的文本行 = 同框软换行 => 直接拼接
- 名札走 lsp 文本精灵（【名】），不进正文流，故无前缀可去
"""
import sys, re

def decode(path):
    d = open(path, 'rb').read()
    return bytes((b ^ 132 for b in d)).decode('cp932', 'replace')
CMD = re.compile('^[A-Za-z_/]')

def extract(t, start_label=None):
    out, buf = ([], None)
    started = not start_label
    nmerge = ncmd = 0
    for raw in t.split('\n'):
        s = raw.strip()
        if not s:
            continue
        if s.startswith('*'):
            if start_label and s.split(';')[0].strip() == start_label:
                started = True
            continue
        if s.startswith(';') or s.startswith('~'):
            continue
        if not started:
            continue
        if s.startswith('csel') or re.match('^select\\s', s):
            if buf:
                out.append(buf)
                buf = None
            body = s[s.find(' '):] if ' ' in s else ''
            for m in re.findall('"([^"]*)"', body):
                m = m.replace('\\', '').strip()
                if m:
                    out.append(m)
            ncmd += 1
            continue
        if s.startswith(':') or CMD.match(s):
            ncmd += 1
            continue
        parts = re.split('[@\\\\]', s)
        for i, body in enumerate(parts):
            body = body.strip()
            if body and (CMD.match(body) or body in ('"', "'")):
                if buf:
                    out.append(buf)
                    buf = None
                continue
            if body:
                if buf is None:
                    buf = body
                else:
                    if body[0] == '\u3000':
                        body = body.lstrip('\u3000')
                    buf += body
                    nmerge += 1
            if i == len(parts) - 1:
                break
            if buf is None:
                continue
            if buf.count('「') + buf.count('『') > buf.count('」') + buf.count('』'):
                continue
            out.append(buf)
            buf = None
    if buf:
        out.append(buf)
    return (out, nmerge, ncmd)

def clean(lines):
    res = []
    for l in lines:
        l = re.sub('![sd]\\d+', '', l)
        l = re.sub('#\\$?[0-9A-Fa-f]{6}', '', l)
        l = re.sub('\\^[^;]*;', '', l) if '^:' in l else l
        l = l.replace('\u3000\u3000', '\u3000').strip()
        if l:
            res.append(l)
    return res
if __name__ == '__main__':
    src, dst = (sys.argv[1], sys.argv[2])
    lab = sys.argv[3] if len(sys.argv) > 3 else None
    out, nm, nc = extract(decode(src), lab)
    out = clean(out)
    print('lines=%d merged=%d cmd=%d' % (len(out), nm, nc), file=sys.stderr)
    open(dst, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
