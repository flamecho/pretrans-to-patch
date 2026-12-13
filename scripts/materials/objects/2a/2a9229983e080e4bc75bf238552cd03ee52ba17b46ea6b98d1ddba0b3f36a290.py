"""遊戯録 NS —— STCM2L 指令流 + 内联字符串记录 扫描器（诊断用）。

指令 = [u32 op][u32 nparams][u32 length] (length=整条指令字节数, 含内联串区)
       + nparams*[p0,p1,p2] (各 u32)
       + 内联串区: 若干 [u32 a][u32 L/4][u32 1][u32 L][utf8][NUL pad]

用法:
  python hakuoki_ns_scan.py <script 文件|目录> [--dump OPCODE]
"""
import sys, os, glob, struct, collections
A4 = lambda n: n + 3 & ~3

def load(path):
    return open(path, 'rb').read()

def code_start(d):
    i = d.find(b'CODE_START_')
    return i + 16 if i >= 0 else None

def strings(body):
    """从指令尾部串区取 [a][L/4][1][L][text] 记录。"""
    out = []
    o = 0
    n = len(body)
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

def walk(d):
    st = code_start(d)
    if st is None:
        return []
    o, n = (st, len(d))
    recs = []
    while o + 12 <= n:
        op, np_, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n:
            break
        body = d[o:o + ln]
        params = body[12:12 + np_ * 12]
        tail = body[12 + np_ * 12:]
        recs.append((o, op, np_, ln, params, tail))
        o += ln
    return recs
JP = lambda s: any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in s))

def main():
    src = sys.argv[1]
    files = sorted(glob.glob(os.path.join(src, '*'))) if os.path.isdir(src) else [src]
    stat = collections.Counter()
    jpstat = collections.Counter()
    sample = {}
    for f in files:
        if not os.path.isfile(f):
            continue
        d = load(f)
        for o, op, np_, ln, params, tail in walk(d):
            stat[op] += 1
            ss = strings(tail)
            if any((JP(s) for a, s in ss)):
                jpstat[op] += 1
                if op not in sample:
                    sample[op] = (f, o, [s for a, s in ss][:3])
    print('指令总数', sum(stat.values()), '文件', len(files))
    print('== 全部 opcode ==')
    for k, v in stat.most_common(30):
        print('  %-10s %5d' % (hex(k), v))
    print('== 含日文串的 opcode ==')
    for k, v in jpstat.most_common(20):
        print('  %-10s %5d   e.g. %s' % (hex(k), v, sample[k][2]))
    for k in jpstat:
        print('   sample', hex(k), sample[k][0], hex(sample[k][1]))
if __name__ == '__main__':
    main()
