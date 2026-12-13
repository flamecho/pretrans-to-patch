import struct, sys, os, io, glob, json

def arc_read(path):
    d = open(path, 'rb').read()
    assert d[:12] == b'PackFile    ', d[:16]
    count = struct.unpack_from('<I', d, 12)[0]
    ents = []
    off = 16
    for _ in range(count):
        name = d[off:off + 16].split(b'\x00')[0].decode('cp932', 'replace')
        o, s = struct.unpack_from('<II', d, off + 16)
        ents.append((name, o, s))
        off += 32
    base = off
    return (d, ents, base)

def arc_get(d, ents, base, name):
    for n, o, s in ents:
        if n == name:
            return d[base + o:base + o + s]
    raise KeyError(name)

def dsc_decompress(data):
    assert data[:16] == b'DSC FORMAT 1.00\x00', data[:16]
    magic = struct.unpack_from('<H', data, 0)[0] << 16
    key = struct.unpack_from('<I', data, 16)[0]
    dec_count = struct.unpack_from('<I', data, 24)[0]

    def update_key():
        nonlocal key
        v0 = 20021 * (key & 65535) & 4294967295
        v1 = (magic | key >> 16) & 4294967295
        v1 = v1 * 20021 + key * 346 & 4294967295
        v1 = v1 + (v0 >> 16) & 65535
        key = (v1 << 16) + (v0 & 65535) + 1 & 4294967295
        return v1 & 255
    hcodes = []
    for i in range(512):
        depth = data[32 + i] - update_key() & 255
        if depth:
            hcodes.append((depth, i))
    hcodes.sort()
    ncount = len(hcodes)
    hnodes = [None] * 1023
    nidx = [[0] * 512, [0] * 512]
    next_idx = 1
    depth_nodes = 1
    depth = 0
    cbuf = 0
    nidx[0][0] = 0
    n = 0
    while n < ncount:
        hni = cbuf
        cbuf ^= 1
        existed = 0
        while n < ncount and hcodes[n][0] == depth:
            hnodes[nidx[hni][existed]] = (False, hcodes[n][1], 0, 0)
            n += 1
            existed += 1
        create = depth_nodes - existed
        for i in range(create):
            idx = nidx[hni][existed + i]
            hnodes[idx] = (True, 0, next_idx, next_idx + 1)
            nidx[cbuf][i * 2] = next_idx
            next_idx += 1
            nidx[cbuf][i * 2 + 1] = next_idx
            next_idx += 1
        depth += 1
        depth_nodes = create * 2
    src = data[544:]
    bitpos = 0

    def nbit():
        nonlocal bitpos
        if bitpos >= len(src) * 8:
            return -1
        b = src[bitpos >> 3] >> 7 - (bitpos & 7) & 1
        bitpos += 1
        return b
    out = bytearray()
    for _ in range(dec_count):
        ni = 0
        while True:
            b = nbit()
            if b < 0:
                raise EOFError
            nd = hnodes[ni]
            ni = nd[2] if b == 0 else nd[3]
            if not hnodes[ni][0]:
                break
        code = hnodes[ni][1]
        if code >= 256:
            off = 0
            for _ in range(12):
                b = nbit()
                if b < 0:
                    break
                off = off << 1 | b
            cnt = (code & 255) + 2
            off += 2
            p = len(out) - off
            for _ in range(cnt):
                out.append(out[p])
                p += 1
        else:
            out.append(code)
    return bytes(out)
V1_INSTS = {0: 1, 1: 1, 2: 1, 8: 1, 9: 1, 10: 1, 23: 1, 25: 1, 63: 1, 123: 3, 126: 1, 127: 2}
FLUSH_OPS = {126, 127, 254, 437}
MSG_OPS = {320, 323, 325}
CHOICE_OP = 352
RUBY_OP = 334

def parse_script(d, encoding='cp932'):
    n = len(d)

    def cstr(a):
        if not 0 <= a < n:
            return None
        e = d.find(b'\x00', a)
        if e < 0:
            return None
        return d[a:e]
    lines = []
    stack = []
    opts = []
    last_push = None
    prev_op = None
    pos = 0
    maxpos = 0
    min_str = None
    while pos + 4 <= n:
        if min_str is not None and pos >= min_str:
            break
        op = struct.unpack_from('<I', d, pos)[0]
        start = pos
        pos += 4

        def rd():
            nonlocal pos
            if pos + 4 > n:
                raise EOFError
            v = struct.unpack_from('<I', d, pos)[0]
            pos += 4
            return v
        try:
            if op == 3:
                a = pos
                v = rd()
                stack.append((a, v))
                last_push = v if prev_op == 32 else None
                if min_str is None or v < min_str:
                    min_str = v
            elif op in MSG_OPS:
                if len(stack) >= 2:
                    name = cstr(stack[-1][1])
                    msg = cstr(stack[-2][1])
                    stack.pop()
                    stack.pop()
                elif len(stack) == 1:
                    msg = cstr(stack[-1][1])
                    stack.pop()
                else:
                    msg = None
                if msg:
                    txt = msg.decode(encoding, 'replace')
                    if txt.strip():
                        lines.append(('message', txt))
            elif op == CHOICE_OP:
                for v in opts:
                    s = cstr(v)
                    if s:
                        txt = s.decode(encoding, 'replace')
                        if txt.strip():
                            lines.append(('choice', txt))
                opts = []
                stack = []
            elif op == RUBY_OP:
                if len(stack) >= 2:
                    stack.pop()
                    stack.pop()
            elif op in V1_INSTS:
                vals = [rd() for _ in range(V1_INSTS[op])]
                if op == 9 and vals and (vals[0] == 2) and (last_push is not None):
                    opts.append(last_push)
                    last_push = None
                if op == 127 and vals:
                    if min_str is None or vals[0] < min_str:
                        min_str = vals[0]
        except EOFError:
            break
        if op in FLUSH_OPS:
            stack = []
        prev_op = op
        if pos <= start:
            break
        maxpos = pos
    return (lines, maxpos)

def extract_all(root, out_txt):
    scripts = []
    for arcname in ('data0100.arc', 'sysprg.arc'):
        p = os.path.join(root, arcname)
        if not os.path.exists(p):
            continue
        d, ents, base = arc_read(p)
        for name, o, s in ents:
            blob = d[base + o:base + o + s]
            if blob[:16] == b'DSC FORMAT 1.00\x00':
                scripts.append((arcname + '/' + name, blob))
    all_lines = []
    stats = []
    for tag, blob in scripts:
        try:
            dec = dsc_decompress(blob)
        except Exception as e:
            stats.append((tag, 'DSCFAIL', str(e)))
            continue
        lines, mp = parse_script(dec)
        all_lines.append((tag, lines))
        stats.append((tag, len(lines), mp, len(dec)))
    with open(out_txt, 'w', encoding='utf-8-sig', newline='\n') as f:
        for tag, lines in all_lines:
            for kind, txt in lines:
                txt = txt.replace('\r', '').replace('\n', '')
                f.write(txt + '\n')
    return (all_lines, stats)
if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    lines, stats = extract_all(root, sys.argv[2] if len(sys.argv) > 2 else 'out.txt')
    for s in stats[:5]:
        print(s)
    print('files', len(lines), 'lines', sum((len(l) for _, l in lines)))
