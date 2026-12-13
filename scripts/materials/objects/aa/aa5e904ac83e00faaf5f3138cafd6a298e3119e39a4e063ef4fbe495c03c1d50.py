# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Laughter Land (WillPlus / RIO bytecode) text extractor.
Pipeline: will_arc(V1) unpack Rio.arc -> ROR2 deobfuscate each WSC object -> RIO disassemble -> cp932 text.
Output: one line per text box (text_n / text_c / text_extend), UTF-8 BOM, LF.
Reference: dogtopus/willplus-adv-tools (opcode.rb, wsc2scr.py, will_arc.py).

Public preparation: the third-party algorithm/table portions named in catalog.json are omitted; their call sites require a separately acquired compatible provider. No platform/title key database is bundled."""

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
import struct, re, os, glob
RIO = _PretransRequiredProfile('PRETRANS_PROFILE_C43855EB14C6')

def read_params(fmt, buf, off):
    vals = []
    p = off
    i = 0
    n = len(fmt)
    while i < n:
        lead = 0
        while i < n and fmt[i].isdigit():
            lead = lead * 10 + int(fmt[i])
            i += 1
        if i >= n:
            break
        c = fmt[i]
        if c == 'Z':
            e = buf.find(b'\x00', p)
            if e < 0:
                e = len(buf)
            vals.append(buf[p:e])
            p = e + 1
            i += 2 if i + 1 < n and fmt[i + 1] == '*' else 1
            continue
        if c == 'x':
            i += 1
            trail = 0
            while i < n and fmt[i].isdigit():
                trail = trail * 10 + int(fmt[i])
                i += 1
            p += trail if trail else lead if lead else 1
            continue
        letter = c
        i += 1
        mod = ''
        if i < n and fmt[i] == '<':
            mod = '<'
            i += 1
        trail = 0
        while i < n and fmt[i].isdigit():
            trail = trail * 10 + int(fmt[i])
            i += 1
        cnt = trail if trail else lead if lead else 1
        for _ in range(cnt):
            if letter == 's':
                v = struct.unpack_from('<h', buf, p)[0]
                p += 2
            elif letter == 'S':
                v = struct.unpack_from('<H', buf, p)[0]
                p += 2
            elif letter == 'i':
                v = struct.unpack_from('<i', buf, p)[0]
                p += 4
            elif letter == 'C':
                v = buf[p]
                p += 1
            elif letter == 'c':
                v = struct.unpack_from('<b', buf, p)[0]
                p += 1
            else:
                raise ValueError('bad fmt ' + letter)
            vals.append(v)
    return (vals, p)

def sub01(buf, off):
    return read_params('Cs<', buf, off)

def opt02(buf, off):
    count = struct.unpack_from('<H', buf, off)[0]
    p = off + 2
    out = [count]
    for _ in range(count):
        v, p = read_params('s<Z*CS<CZ*', buf, p)
        out.extend(v)
    return (out, p)

def sub03(buf, off):
    return read_params('CS<Cs<', buf, off)

def sub4a(buf, off):
    return read_params('Cs<2i<s<', buf, off)
POST = {'sub01': sub01, 'opt02': opt02, 'sub03': sub03, 'sub4a': sub4a}
CTRL = re.compile('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]')
BSL = re.compile('\\\\[A-Za-z]')
import unicodedata
PUA = re.compile('[\\uE000-\\uF8FF]')
RUBY = re.compile('\\{([^{}:：]*)[：:][^{}]*\\}')

def clean(s):
    s = s.replace('\r', ' ').replace('\n', ' ')
    s = CTRL.sub(' ', s)
    s = BSL.sub(' ', s)
    s = re.sub('\\s+', ' ', s).strip()
    return s

def fix_chars(s):
    s = RUBY.sub('\\1', s)
    out = []
    for c in s:
        o = ord(c)
        if 65382 <= o <= 65439:
            out.append(unicodedata.normalize('NFKC', c))
        else:
            out.append(c)
    s = ''.join(out)
    s = PUA.sub('', s)
    return s

def disassemble(scr):
    off = 0
    n = len(scr)
    while off < n:
        op = scr[off]
        if op not in RIO:
            z = scr.find(b'\x00', off)
            if z < 0:
                z = n
            yield (off, 'INVALID', list(scr[off:z]))
            off = z + 1
            continue
        fmt = RIO[op]
        base = off + 1
        if fmt[0] is None:
            yield (off, fmt[1] if len(fmt) > 1 else op, [])
            off = base
            continue
        if len(fmt) > 2 and fmt[2] in POST:
            params, base = POST[fmt[2]](scr, base)
            yield (off, fmt[1] if len(fmt) > 1 else op, params)
            off = base
            continue
        params, base = read_params(fmt[0], scr, base)
        name = fmt[1] if len(fmt) > 1 else op
        if not (fmt[0].endswith('Z*') or op == 2):
            if base < n and scr[base] == 0:
                base += 1
        yield (off, name, params)
        off = base

def extract_boxes(scr):
    boxes = []
    prev = None
    for off, name, params in disassemble(scr):
        if name == 'text_n':
            t = fix_chars(clean(params[1].decode('cp932', 'replace')))
            boxes.append(('', t))
            prev = len(boxes) - 1
        elif name == 'text_c':
            t = fix_chars(clean(params[2].decode('cp932', 'replace')))
            if t:
                boxes.append(('', t))
                prev = len(boxes) - 1
        elif name == 'text_extend':
            t = fix_chars(clean(params[-1].decode('cp932', 'replace')))
            if boxes:
                boxes[prev] = ('', boxes[prev][1] + t)
            else:
                boxes.append(('', t))
    return boxes

def parse_will_arc(data):
    ntypes = struct.unpack_from('<I', data, 0)[0]
    p = 4
    types = []
    for _ in range(ntypes):
        nm = data[p:p + 4].split(b'\x00')[0].decode('ascii', 'replace')
        sz = struct.unpack_from('<I', data, p + 4)[0]
        ofs = struct.unpack_from('<I', data, p + 8)[0]
        types.append((nm, sz, ofs))
        p += 12
    objs = []
    for i in range(types[0][1]):
        b = types[0][2] + i * 17
        nm = data[b:b + 9].split(b'\x00')[0].decode('ascii', 'replace')
        sz = struct.unpack_from('<I', data, b + 9)[0]
        ofs = struct.unpack_from('<I', data, b + 13)[0]
        objs.append((nm, ofs, sz))
    return objs

def name_key(nm):
    parts = nm.split('_')
    try:
        return (int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)
    except:
        return (9999, 0)
if __name__ == '__main__':
    import sys
    rio = glob.glob(__import__('os').environ.get('PRETRANS_PATH_3E624347166E', 'input/Rio.arc'))
    if not rio:
        rio = glob.glob('**/Rio.arc', recursive=True)
    data = open(rio[0], 'rb').read()
    objs = parse_will_arc(data)
    kana = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
    out = []
    for nm, ofs, sz in sorted(objs, key=lambda o: name_key(o[0])):
        if sz < 50:
            continue
        raw = data[ofs:ofs + sz]
        deb = bytes(((b >> 2 | b << 6) & 255 for b in raw))
        try:
            boxes = extract_boxes(deb)
        except Exception:
            continue
        for _, t in boxes:
            if kana.search(t):
                out.append(t)
    out = [l for l in out if l.strip()]
    txt = '\n'.join(out)
    path = __import__('os').environ.get('PRETRANS_PATH_A678685BDBCD', 'input/[JP]Laughter Land.txt')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\ufeff' + txt + '\n')
    print('WROTE', path, 'lines', len(out))
