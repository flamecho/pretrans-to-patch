"""SympathyKiss STCM2L 探针：walk 指令链、统计 op、抽样串。"""
import sys, os, glob, struct, collections
A4 = lambda n: n + 3 & ~3

def readrec(d, off):
    if off < 0 or off + 16 > len(d) or off % 4:
        return None
    a, l4, one, L = struct.unpack_from('<4I', d, off)
    if a == 0 and one == 1 and (L == l4 * 4):
        body = off + 16
    else:
        l4, one, L = struct.unpack_from('<3I', d, off)
        if one != 1 or L != l4 * 4:
            return None
        body = off + 12
    if not 4 <= L <= 20000 or body + L > len(d):
        return None
    raw = d[body:body + L]
    z = raw.find(b'\x00')
    if z < 0:
        z = len(raw)
    if raw[z:].strip(b'\x00'):
        return None
    try:
        return raw[:z].decode('utf-8')
    except Exception:
        return None

def walk(d):
    i = d.find(b'CODE_START_')
    if i < 0:
        return []
    o, n, out = (i + 16, len(d), [])
    while o + 12 <= n:
        op, argc, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n or (argc > 200):
            break
        args = struct.unpack_from('<%dI' % (argc * 3), d, o + 12) if argc else ()
        ss = [readrec(d, args[k * 3]) for k in range(argc)]
        out.append((o, op, argc, ln, ss))
        o += ln
    return (out, o, n)
if __name__ == '__main__':
    files = sys.argv[1:]
    if len(files) == 1 and os.path.isdir(files[0]):
        files = sorted(glob.glob(os.path.join(files[0], '*.DAT')))
    ops = collections.Counter()
    endl = []
    for f in files[:3]:
        d = open(f, 'rb').read()
        ins, end, n = walk(d)
        print('==', os.path.basename(f), len(d), 'instr', len(ins), 'end', hex(end), 'gap', n - end)
        for o, op, argc, ln, ss in ins:
            ops[op] += 1
        for o, op, argc, ln, ss in ins[:40]:
            print('  %6x op=%7x argc=%2d len=%3d %s' % (o, op, argc, ln, ' | '.join(((s or '.')[:24] for s in ss))))
        print('  ... tail')
        for o, op, argc, ln, ss in ins[-6:]:
            print('  %6x op=%7x argc=%2d len=%3d %s' % (o, op, argc, ln, ' | '.join(((s or '.')[:24] for s in ss))))
        endl.append(ins)
    print('TOP OPS', ops.most_common(20))
