"""プリPia DCVM 解析库（本轮定值：STBL 索引 + FTBL 索引调用约定）"""
import struct, re, sys
OPLEN = [1, 1, 2, 2, 1, 1, 9, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 5, 3, 2, 3, 2, 1, 5, 1, 1, 1, 1, 1, 1, 1, 1, 5, 1, 1, 1, 1, 1, 5, 1, 1, 1, 1, 5, 5, 5, 1, 1, 1]
OP_SYSCALL, OP_CALL, OP_PCALL = (10, 11, 71)
OP_PUSHIW, OP_PUSHIH, OP_PUSHIB = (48, 49, 50)
PUSHES = (48, 49, 50, 51, 52)
OP_STR = 55
OP_JMP, OP_JMPT, OP_JMPF = (31, 32, 33)

def secs(b):
    out = {}
    i = 16
    while i + 8 <= len(b):
        tag = b[i:i + 4].decode('latin1')
        sz = struct.unpack_from('<I', b, i + 4)[0]
        if sz < 8:
            break
        out[tag.strip()] = (i, sz)
        i += sz
    return out

class Mod:

    def __init__(self, path):
        self.path = path
        b = open(path, 'rb').read()
        self.raw = b
        S = secs(b)
        self.S = S
        self.co, cs = S['CODE']
        self.code = b[self.co + 8:self.co + cs]
        so, ss = S['STR']
        self.strseg = b[so + 16:so + ss]
        to, ts = S['STBL']
        self.tbl = list(struct.unpack_from('<%dI' % ((ts - 12) // 4), b, to + 12))
        fo, fs = S['FTBL']
        self.ftbl = [struct.unpack_from('<III', b, fo + 12 + i * 12) for i in range((fs - 12) // 12)]
        self._cache = {}
        self.ops = self._decode()

    def _decode(self):
        code = self.code
        ops = []
        p = 20
        L = len(code)
        while p < L - 1:
            if code[p] != 195:
                p += 1
                continue
            op = code[p + 1]
            p += 2
            if op >= 80:
                continue
            n = OPLEN[op] - 1
            a = None
            if n == 1:
                a = code[p]
            elif n == 2:
                a = int.from_bytes(code[p:p + 2], 'little')
            elif n == 4:
                a = int.from_bytes(code[p:p + 4], 'little')
            elif n == 8:
                a = int.from_bytes(code[p:p + 8], 'little')
            ops.append((p, op, a))
            p += n
        return ops

    def S_(self, i):
        if i is None or not 0 <= i < len(self.tbl):
            return None
        if i in self._cache:
            return self._cache[i]
        o = self.tbl[i]
        e = self.strseg.find(b'\x00', o)
        if e < 0:
            e = len(self.strseg)
        try:
            t = self.strseg[o:e].decode('cp932')
        except Exception:
            t = None
        self._cache[i] = t
        return t

    def names(self):
        out = []
        for a, k, c in self.ftbl:
            out.append(self.S_(a))
        return out

    def calls(self):
        st = []
        ev = []
        for off, op, a in self.ops:
            if op in PUSHES:
                st.append(('i', a))
            elif op == OP_STR:
                v = st.pop() if st else ('?', None)
                st.append(('s', v[1]))
            elif op in (OP_CALL, OP_PCALL, OP_SYSCALL):
                f = st.pop()[1] if st else None
                na = st.pop()[1] if st else None
                if isinstance(na, int) and 0 <= na <= 10 and isinstance(f, int):
                    args = st[-na:] if na else []
                    ev.append((off, f, na, args, op))
                    del st[len(st) - na:]
            else:
                st.append(('?', None))
        return ev
