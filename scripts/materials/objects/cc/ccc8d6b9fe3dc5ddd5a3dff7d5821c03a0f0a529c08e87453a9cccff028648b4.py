"""STCM2L 指令流 trace（诊断）：逐条打印 op / 参数 / 串。"""
import sys, struct
A4 = lambda n: n + 3 & ~3

def strings(body):
    out, o, n = ([], 0, len(body))
    while o + 16 <= n:
        a, l4, one, L = struct.unpack_from('<4I', body, o)
        if one != 1 or L % 4 or L < 4 or (o + 16 + L > n):
            break
        raw = body[o + 16:o + 16 + L].rstrip(b'\x00')
        try:
            s = raw.decode('utf-8')
        except Exception:
            break
        if A4(len(raw) + 1) != L:
            break
        out.append((a, s))
        o += 16 + L
    return out

def walk(path):
    d = open(path, 'rb').read()
    i = d.find(b'CODE_START_')
    if i < 0:
        return []
    o, n, recs = (i + 16, len(d), [])
    while o + 12 <= n:
        op, np_, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n:
            break
        body = d[o:o + ln]
        params = [struct.unpack_from('<3I', body, 12 + k * 12) for k in range(np_)]
        recs.append((o, op, params, strings(body[12 + np_ * 12:])))
        o += ln
    return recs

def main():
    path = sys.argv[1]
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else 10 ** 9
    recs = walk(path)
    print('records', len(recs))
    for k, (o, op, params, ss) in enumerate(recs):
        if not lo <= k < hi:
            continue
        ps = ' '.join(('%x,%x,%x' % p for p in params))
        txt = ' | '.join((repr(s) for a, s in ss))
        print('%4d %08x op=%-10s np=%d  %s   %s' % (k, o, hex(op), len(params), ps, txt))
if __name__ == '__main__':
    main()
