"""Minimal Squirrel 3.0 closure-stream parser for Slow Damage .nut (SCRP) files."""
import struct, sys, os
OT = {1: 'null', 2: 'int', 4: 'float', 8: 'bool', 16: 'string'}
OPNAMES = {0: 'LINE', 1: 'LOAD', 2: 'LOADINT', 3: 'LOADFLOAT', 4: 'DLOAD', 5: 'TAILCALL', 6: 'CALL', 7: 'PREPCALL', 8: 'PREPCALLK', 9: 'GETK', 10: 'MOVE', 11: 'NEWSLOT', 12: 'DELETE', 13: 'SET', 14: 'GET', 15: 'EQ', 16: 'NE', 17: 'ADD', 18: 'SUB', 19: 'MUL', 20: 'DIV', 21: 'MOD', 22: 'BITW', 23: 'RETURN', 24: 'LOADNULLS', 25: 'LOADROOT', 26: 'LOADBOOL', 27: 'DMOVE', 28: 'JMP', 29: 'JCMP', 30: 'JZ', 31: 'SETOUTER', 32: 'GETOUTER', 33: 'NEWOBJ', 34: 'APPENDARRAY', 35: 'COMPARITH', 36: 'INC', 37: 'INCL', 38: 'PINC', 39: 'PINCL', 40: 'CMP', 41: 'EXISTS', 42: 'INSTANCEOF', 43: 'AND', 44: 'OR', 45: 'NEG', 46: 'NOT', 47: 'BWNOT', 48: 'CLOSURE', 49: 'YIELD', 50: 'RESUME', 51: 'FOREACH', 52: 'POSTFOREACH', 53: 'CLONE', 54: 'TYPEOF', 55: 'PUSHTRAP', 56: 'POPTRAP', 57: 'THROW', 58: 'NEWSLOTA', 59: 'GETBASE', 60: 'CLOSE'}

class Reader:

    def __init__(self, d, pos=0):
        self.d = d
        self.p = pos

    def u32(self):
        v = struct.unpack_from('<I', self.d, self.p)[0]
        self.p += 4
        return v

    def i32(self):
        v = struct.unpack_from('<i', self.d, self.p)[0]
        self.p += 4
        return v

    def read_i32_safe(self):
        if self.p + 4 > len(self.d):
            return None
        return self.i32()

    def bytes(self, n):
        v = self.d[self.p:self.p + n]
        self.p += n
        return v

    def tag(self, expect=None):
        v = self.bytes(4)
        if expect is not None and v != expect:
            raise ValueError(f'tag {v!r} != {expect!r} at {self.p - 4:#x}')
        return v

def dec_str(b):
    for enc in ('utf-8', 'cp932'):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode('cp932', 'replace')

def read_obj(r):
    t = r.u32()
    base = t & 16777215
    if base == 16:
        n = r.u32()
        return ('str', dec_str(r.bytes(n)))
    if base == 2:
        return ('int', r.i32())
    if base == 8:
        return ('bool', r.i32())
    if base == 4:
        return ('float', struct.unpack('<f', r.bytes(4))[0])
    if base == 1:
        return ('null', None)
    raise ValueError(f'unknown obj type {t:#x} at {r.p - 4:#x}')

def read_int(r):
    return r.i32()

class Func:

    def __init__(self):
        self.sourcename = None
        self.name = None
        self.counts = None
        self.literals = []
        self.params = []
        self.outers = []
        self.locals = []
        self.lineinfos = []
        self.defaults = []
        self.instr = []
        self.funcs = []
        self.stacksize = 0
        self.bgenerator = 0
        self.varparams = 0

def parse_func(r):
    f = Func()
    r.tag(b'TRAP')
    f.sourcename = read_obj(r)
    f.name = read_obj(r)
    r.tag(b'TRAP')
    c = [read_int(r) for _ in range(8)]
    f.counts = c
    nl, np_, no, nlv, nli, ndp, ni, nf = c
    r.tag(b'TRAP')
    f.literals = [read_obj(r) for _ in range(nl)]
    r.tag(b'TRAP')
    f.params = [read_obj(r) for _ in range(np_)]
    r.tag(b'TRAP')
    for _ in range(no):
        ty = r.u32()
        src = read_obj(r)
        nm = read_obj(r)
        f.outers.append((ty, src, nm))
    r.tag(b'TRAP')
    for _ in range(nlv):
        nm = read_obj(r)
        pos = r.u32()
        so = r.u32()
        eo = r.u32()
        f.locals.append((nm, pos, so, eo))
    r.tag(b'TRAP')
    f.lineinfos = list(r.bytes(8 * nli))
    r.tag(b'TRAP')
    f.defaults = [r.i32() for _ in range(ndp)]
    r.tag(b'TRAP')
    f.instr_pos = r.p
    for _ in range(ni):
        arg1 = r.i32()
        op = r.bytes(1)[0]
        a0 = r.bytes(1)[0]
        a2 = r.bytes(1)[0]
        a3 = r.bytes(1)[0]
        f.instr.append((op, arg1, a0, a2, a3))
    r.tag(b'TRAP')
    for _ in range(nf):
        f.funcs.append(parse_func(r))
    tail_start = r.p
    f.tail = list(r.d[r.p:r.p + 6])
    f.stacksize = r.read_i32_safe()
    f.bgenerator = r.bytes(1)[0] if r.p < len(r.d) else None
    f.varparams = r.bytes(1)[0] if r.p < len(r.d) else None
    f.tail_start = tail_start
    return f

def load(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'SCRP', d[:4]
    hdr = struct.unpack_from('<I', d, 4)[0]
    a, b = struct.unpack_from('<II', d, 8)
    r = Reader(d, hdr)
    prefix = d[hdr:hdr + 2]
    r.p = hdr + 2
    if d[r.p:r.p + 4] == b'RIQS':
        r.tag(b'RIQS')
        schar = r.u32()
        f = parse_func(r)
        r.tag(b'LIAT')
        return (f, (hdr, a, b, prefix, schar))
    r.p = hdr
    r.tag(b'RIQS')
    schar = r.u32()
    f = parse_func(r)
    r.tag(b'LIAT')
    return (f, (hdr, a, b, prefix, schar))

def fmt_obj(o):
    if o[0] == 'str':
        s = o[1]
        if len(s) > 60:
            s = s[:57] + '...'
        return repr(s)
    return f'{o[0]}:{o[1]}'

def dump_instr(f, show_all=True):
    out = []
    for i, (op, arg1, a0, a2, a3) in enumerate(f.instr):
        nm = OPNAMES.get(op, f'OP{op:#x}')
        extra = ''
        if op in (1, 8, 9, 11, 14, 13) and 0 <= arg1 < len(f.literals):
            extra = ' ' + fmt_obj(f.literals[arg1])
        out.append(f'{i:4d} {nm:12s} a1={arg1:<5d} a0={a0:<4d} a2={a2:<4d} a3={a3:<4d}{extra}')
    return '\n'.join(out)

def walk(f, depth=0):
    print('  ' * depth + f'FUNC {fmt_obj(f.name)} src={fmt_obj(f.sourcename)} counts={f.counts} stack={f.stacksize}')
    for i, l in enumerate(f.literals):
        if l[0] == 'str' and (i < 8 or len(l[1]) < 80):
            pass
    for sub in f.funcs:
        walk(sub, depth + 1)
if __name__ == '__main__':
    path = sys.argv[1]
    f, meta = load(path)
    print('meta', meta)
    walk(f)
    if len(sys.argv) > 2:
        print(dump_instr(f))
