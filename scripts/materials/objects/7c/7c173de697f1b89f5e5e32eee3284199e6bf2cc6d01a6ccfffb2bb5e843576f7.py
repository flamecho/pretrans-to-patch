raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, re, sys
u = lambda d, o: struct.unpack_from('<I', d, o)[0]

def walk(d):
    i = d.find(b'CODE_START_')
    o = i + 12
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (u(d, o), u(d, o + 4), u(d, o + 8), u(d, o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, tuple((u(d, o + 16 + 12 * j) for j in range(np_)))))
        o += ln
    return out

def txt(d, p):
    if not 0 < p < len(d) - 16:
        return None
    a, b, c, L = (u(d, p), u(d, p + 4), u(d, p + 8), u(d, p + 12))
    if a != 0 or c != 1 or L > 4096 or (b != L // 4) or (p + 16 + L > len(d)):
        return None
    try:
        return d[p + 16:p + 16 + L].decode('cp932')
    except:
        return None
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
for fn in ['0.DAT', '103.DAT', '122.DAT', '114.DAT']:
    d = open('story/SCRIPT/' + fn, 'rb').read()
    agg = collections.defaultdict(lambda: [0, 0, 0])
    smp = {}
    for o, ic, op, np_, ln, ps in walk(d):
        if ic != 1:
            continue
        t = [txt(d, p) for p in ps]
        L = [len(x) for x in t if x and jp.search(x)]
        if L:
            agg[op, np_][0] += len(L)
            agg[op, np_][1] += sum(L)
            if (op, np_) not in smp:
                smp[op, np_] = [x for x in t if x][:2]
    print('==', fn)
    for k, v in sorted(agg.items(), key=lambda kv: -kv[1][0])[:6]:
        print('  ', k, 'n=%d avg=%.1f' % (v[0], v[1] / v[0]), smp[k])
