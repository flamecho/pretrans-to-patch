"""位打包假设检验:
 gap = 22 + payload(若干字节, 末字节低 bit 为终止标志?)
 检验: 把 payload 位流按宽度 w 切成若干"符号", 且符号值 < 128(假名数),
 看是否 (a) 各样本切分合理 (b) 同一符号值总对应同一假名。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections
data = json.load(open('gap22.json'))
print('样本:', len(data))
samp = [d for d in data if len(d) > 0 and len(bytes.fromhex(d['g'])) >= 3]
print('可用:', len(samp))

def bits_of(bs, msb=True):
    out = []
    for b in bs:
        if msb:
            for i in range(7, -1, -1):
                out.append(b >> i & 1)
        else:
            for i in range(8):
                out.append(b >> i & 1)
    return out

def try_width(w, msb=True):
    """把 payload(去掉首字节22) 按 w 位切; 末段若不足 w 则可能未用。"""
    pair = collections.defaultdict(collections.Counter)
    ok = 0
    for d in samp:
        bs = bytes.fromhex(d['g'])[1:]
        bt = bits_of(bs, msb)
        syms = []
        for i in range(0, len(bt) - w + 1, w):
            v = 0
            for j in range(w):
                v = v << 1 | bt[i + j]
            syms.append(v)
        if any((v >= 256 for v in syms)):
            continue
        ok += 1
        for i, v in enumerate(syms):
            if i < len(d['fill']):
                pair[v][d['fill'][i]] += 1
    if not pair:
        return None
    cons = []
    for v, c in pair.items():
        tot = sum(c.values())
        top = c.most_common(1)[0]
        cons.append(top[1] / tot)
    return (ok, len(pair), sum(cons) / len(cons) if cons else 0)
print()
print('w   ok   distinct  avg_consistency')
best = None
for w in range(6, 21):
    for msb in (True, False):
        r = try_width(w, msb)
        if r:
            ok, nd, cons = r
            print('%-3d %-5s %-4d %-9d %.3f' % (w, 'MSB' if msb else 'LSB', ok, nd, cons))
            if best is None or cons > best[0]:
                best = (cons, w, msb, r)
print()
print('最佳:', best[1:] if best else None)
