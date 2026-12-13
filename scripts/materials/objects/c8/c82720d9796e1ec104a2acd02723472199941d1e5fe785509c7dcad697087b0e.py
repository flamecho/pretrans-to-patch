"""输出每行所属标签，用于重复块定位"""
import sys, re
sys.path.insert(0, '.')
from extract_ns import decode, CMD

def run(path, out):
    t = decode(path)
    buf = None
    lab = None
    rows = []
    for raw in t.split('\n'):
        s = raw.strip()
        if not s:
            continue
        if s.startswith('*'):
            lab = s[1:].split(';')[0].strip()
            continue
        if s.startswith(';') or s.startswith(':') or CMD.match(s):
            continue
        parts = re.split('[@\\\\]', s)
        for i, body in enumerate(parts):
            body = body.strip()
            if body:
                if buf is None:
                    buf = body
                else:
                    if body[0] == '\u3000':
                        body = body.lstrip('\u3000')
                    buf += body
            if i == len(parts) - 1:
                break
            if buf is None:
                continue
            if buf.count('「') > buf.count('」'):
                continue
            rows.append((lab, buf))
            buf = None
    if buf:
        rows.append((lab, buf))
    open(out, 'w', encoding='utf-8').write('\n'.join(('%s\t%s' % (a, b) for a, b in rows)))
if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2])
