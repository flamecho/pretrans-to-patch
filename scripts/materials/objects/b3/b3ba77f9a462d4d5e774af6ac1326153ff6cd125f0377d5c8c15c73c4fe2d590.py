"""STCM2L opcode 探针：统计 op 频次 + 打印含日文的记录样本。"""
import sys, struct, collections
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
        out.append(s)
        o += 16 + L
    return out

def walk(path):
    d = open(path, 'rb').read()
    i = d.find(b'CODE_START_')
    if i < 0:
        return ([], None)
    o, n, recs = (i + 16, len(d), [])
    while o + 12 <= n:
        op, np_, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n:
            break
        recs.append((o, op, np_, ln, strings(d[o + 12 + np_ * 12:o + ln])))
        o += ln
    return (recs, o)
if __name__ == '__main__':
    p = sys.argv[1]
    recs, end = walk(p)
    print('recs=%d end=%d size=%d' % (len(recs), end or 0, len(open(p, 'rb').read())))
    c = collections.Counter((r[1] for r in recs))
    print('ops:', ' '.join(('%x:%d' % (k, v) for k, v in c.most_common(14))))
    shown = 0
    for o, op, np_, ln, ss in recs:
        if shown >= 30:
            break
        if any((any(('\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' for ch in s)) for s in ss)):
            print('  %06x op=%03x np=%d ln=%4d %s' % (o, op, np_, ln, [s[:40] for s in ss]))
            shown += 1
