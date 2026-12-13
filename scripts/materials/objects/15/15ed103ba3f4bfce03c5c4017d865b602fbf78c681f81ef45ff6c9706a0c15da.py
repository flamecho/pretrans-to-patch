"""STCM2L(NS/IF) 探针 v2：按 [op][np][len] 走指令流，payload 内按 12B 头取串。"""
import sys, struct, collections
A4 = lambda n: n + 3 & ~3

def scan_strings(body, base):
    out, i, n = ([], 0, len(body))
    while i + 12 <= n:
        l4, one, L = struct.unpack_from('<3I', body, i)
        if one == 1 and L == l4 * 4 and (4 <= L <= 32768) and (i + 12 + L <= n):
            raw = body[i + 12:i + 12 + L].rstrip(b'\x00')
            if raw:
                try:
                    s = raw.decode('utf-8')
                except Exception:
                    s = None
                if s is not None and A4(len(raw) + 1) == L and all((ord(c) >= 32 for c in s)):
                    out.append((base + i, s))
                    i += 12 + L
                    continue
        i += 4
    return out

def walk(path):
    d = open(path, 'rb').read()
    i = d.find(b'CODE_START_')
    o, n, recs = (i + 16, len(d), [])
    while o + 12 <= n:
        op, np_, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n or (np_ > 64):
            break
        recs.append((o, op, np_, ln, scan_strings(d[o + 12:o + ln], o + 12)))
        o += ln
    return (recs, o, n)
if __name__ == '__main__':
    recs, end, size = walk(sys.argv[1])
    print('recs=%d end=0x%x size=0x%x' % (len(recs), end, size))
    c = collections.Counter((r[1] for r in recs))
    ws = collections.Counter((r[1] for r in recs if r[4]))
    print('op(with str):', ' '.join(('0x%x:%d' % (k, v) for k, v in ws.most_common(12))))
    print('op(all):', ' '.join(('0x%x:%d' % (k, v) for k, v in c.most_common(10))))
    k = 0
    for o, op, np_, ln, ss in recs:
        if ss and k < 25:
            print('  %06x op=0x%x np=%d ln=%d %s' % (o, op, np_, ln, [s[:38] for s in ss]))
            k += 1
