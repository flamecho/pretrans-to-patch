# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""SCR 3.00 (Takuyo gss / Switch) disassembler.
instr: op u16, size u16 (total bytes incl. 6-byte header), id u16, operands <u8 type><data>
"""
import struct
SIZES = {0: 1, 1: 4, 2: 2, 3: None, 4: 2, 5: 4, 6: 2, 7: 2, 8: 2}

def disasm(b, start=16):
    i, n = (start, len(b))
    out = []
    while i + 6 <= n:
        op = struct.unpack_from('<H', b, i)[0]
        size = struct.unpack_from('<H', b, i + 2)[0]
        if size < 6 or i + size > n:
            return (out, (i, 'sizebad', size))
        ident = struct.unpack_from('<H', b, i + 4)[0]
        p = i + 6
        ops = []
        ok = True
        while p < i + size:
            t = b[p]
            p += 1
            if t == 3:
                e = b.find(b'\x00', p, i + size + 1)
                if e < 0 or e > i + size:
                    return (out, (i, 'str', t))
                ops.append((3, b[p:e].decode('cp932', 'replace')))
                p = e + 1
            else:
                sz = SIZES.get(t)
                if sz is None:
                    return (out, (i, 'type%#x' % t, t))
                if p + sz > i + size:
                    return (out, (i, 'ovf', t))
                ops.append((t, b[p:p + sz].hex()))
                p += sz
        if p != i + size:
            return (out, (i, 'misalign', (p - i, size)))
        out.append((i, op, size, ident, ops))
        i += size
    return (out, None)
