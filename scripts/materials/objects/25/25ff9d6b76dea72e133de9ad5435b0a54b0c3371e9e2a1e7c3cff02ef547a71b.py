"""Artemis Engine .ast (astver 2.0) Lua-like 解析器"""
import _ptp_source_config_e4007157ff as _ptp_config
import re

class T:
    """Lua-like table: 同时保存数组元素与键值对"""
    __slots__ = ('arr', 'map')

    def __init__(self):
        self.arr = []
        self.map = {}
_TOK = re.compile('\n    \\s+\n  | (?P<str>"(?:[^"\\\\]|\\\\.)*")\n  | (?P<num>-?\\d+\\.\\d+|-?\\d+)\n  | (?P<id>[A-Za-z_][A-Za-z0-9_]*)\n  | (?P<sym>[{}\\[\\]=,;])\n', re.VERBOSE)

class Parser:

    def __init__(self, s):
        self.s = s
        self.i = 0
        self.n = len(s)

    def skip(self):
        while self.i < self.n and self.s[self.i] in ' \t\r\n':
            self.i += 1

    def peek(self, k=0):
        return self.s[self.i + k] if self.i + k < self.n else ''

    def parse_value(self):
        self.skip()
        c = self.peek()
        if c == '{' or c == '[':
            return self.parse_table()
        if c == '"' or c == "'":
            return self.parse_string()
        if c == '-' or c.isdigit():
            return self.parse_num()
        return self.parse_bare()

    def parse_string(self):
        q = self.peek()
        j = self.s.index(q, self.i + 1)
        v = self.s[self.i + 1:j]
        self.i = j + 1
        return v

    def parse_num(self):
        m = re.match('-?\\d+\\.\\d+|-?\\d+', self.s[self.i:])
        v = m.group(0)
        self.i += len(v)
        return float(v) if '.' in v else int(v)

    def parse_bare(self):
        m = re.match('[A-Za-z_][A-Za-z0-9_]*', self.s[self.i:])
        if not m:
            raise ValueError('bareword? at %d: %r' % (self.i, self.s[self.i:self.i + 40]))
        v = m.group(0)
        self.i += len(v)
        return v

    def parse_table(self):
        op = self.peek()
        assert op == '{' or op == '['
        cl = '}' if op == '{' else ']'
        self.i += 1
        t = T()
        while True:
            self.skip()
            c = self.peek()
            if c == cl:
                self.i += 1
                break
            if c == '':
                raise ValueError('unexpected EOF in table')
            save = self.i
            key = None
            m = re.match('(?:[A-Za-z_][A-Za-z0-9_]*|\\[[^\\]]*\\])\\s*=', self.s[self.i:])
            if m:
                key = m.group(0).split('=')[0].strip()
                self.i += m.end()
            val = self.parse_value()
            if key is not None:
                t.map[key] = val
            else:
                t.arr.append(val)
            self.skip()
            if self.peek() == ',':
                self.i += 1
        return t

def parse_text(s):
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    p = Parser(s)
    out = {}
    while True:
        p.skip()
        if p.i >= p.n:
            break
        m = re.match('[A-Za-z_][A-Za-z0-9_]*\\s*=', s[p.i:])
        if not m:
            raise ValueError('top-level parse failed at %d: %r' % (p.i, s[p.i:p.i + 60]))
        key = m.group(0)[:-1].strip()
        p.i += m.end()
        out[key] = p.parse_value()
    return out
if __name__ == '__main__':
    import sys, glob, collections
    tags = collections.Counter()
    npages = collections.Counter()
    roots = collections.Counter()
    files = sorted(glob.glob(_ptp_config.value('input_2549ab1612')))
    for fp in files:
        d = parse_text(open(fp, encoding='utf-8').read())
        roots[list(d.keys())[0] if d else '?'] += 1
        root = d.get('ast') or d.get('dic')
        for bname, blk in root.map.items():
            if not isinstance(blk, T):
                continue
            if 'text' in blk.map:
                txt = blk.map['text']
                ja = txt.map.get('ja') if isinstance(txt, T) else None
                if isinstance(ja, T):
                    npages[len(ja.arr)] += 1
                    for page in ja.arr:
                        if isinstance(page, T):
                            for e in page.arr:
                                if isinstance(e, T):
                                    if e.arr:
                                        tags[str(e.arr[0])] += 1
    print('roots', dict(roots))
    print('pages-per-text dist', dict(npages))
    print('inline tags:')
    for k, v in tags.most_common(60):
        print('   %-20s %d' % (k, v))
