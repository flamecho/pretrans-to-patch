raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, glob, re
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
rows = []
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = walk(d)
    best = None
    agg = collections.defaultdict(lambda: [0, 0])
    for o, ic, op, np_, ln, ps in ins:
        if ic != 1:
            continue
        t = [txt(d, p) for p in ps]
        if not any(t):
            continue
        L = [len(x) for x in t if x and jp.search(x)]
        if L:
            agg[op][0] += len(L)
            agg[op][1] += sum(L)
    if agg:
        best = max(agg.items(), key=lambda kv: kv[1][1] / kv[1][0])
        rows.append((f.split('\\')[-1], best[0], best[1][0], round(best[1][1] / best[1][0], 1)))
print(len(rows))
for r in rows[:40]:
    print(r)
