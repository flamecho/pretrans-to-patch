"""用 tri-gram 语言模型实测不同 (maxgap, maxbox) 下输出的整体流畅度, 选最优参数"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, io, json, math, struct, collections
from final_v9 import tokenize, build_tokens, support_set
LM = json.load(open('lm3.json', encoding='utf-8'))
TRI = dict(LM['tri'])
BI = dict(LM['bi'])
UNI = dict(LM['uni'])
TOT = sum(UNI.values()) or 1

def lp(a, b, c):
    """log P(c | a,b) 带回退"""
    if a and b:
        k3 = a + b + c
        k2 = a + b
        if k3 in TRI and k2 in BI and (BI[k2] > 0):
            return math.log((TRI[k3] + 0.1) / (BI[k2] + 0.1 * len(UNI)))
    if b:
        k2 = b + c
        k1 = b
        if k2 in BI and k1 in UNI and (UNI[k1] > 0):
            return math.log((BI[k2] + 0.1) / (UNI[k1] + 0.1 * len(UNI)))
    if c in UNI:
        return math.log(UNI[c] / TOT)
    return math.log(1e-07)

def score(t):
    if len(t) < 2:
        return 0.0
    s = 0.0
    for i in range(len(t)):
        a = t[i - 2] if i >= 2 else '^'
        b = t[i - 1] if i >= 1 else '^'
        s += lp(a, b, t[i])
    return s / max(1, len(t) - 0)

def build(e, sup, maxgap, maxbox, minlen):
    runs = build_tokens(tokenize(e))
    lines = []
    cur = ''
    prev_end = None
    TERM = '。．！？!?…―）」』】'
    for st, en, txt in runs:
        gap = st - prev_end if prev_end is not None else 0
        prev_end = en
        if not cur:
            cur = txt
            continue
        new = gap >= maxgap or len(cur) >= maxbox or (cur[-1] in TERM and len(cur) >= 5)
        if new:
            lines.append(cur)
            cur = txt
        else:
            cur += txt
    if cur:
        lines.append(cur)
    out = []
    for t in lines:
        t = t.strip()
        if len(t) < minlen:
            continue
        jp = sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959))
        if jp < 1:
            continue
        if any((not (c in sup or c.isascii() or 12288 <= ord(c) <= 12351) for c in t)):
            continue
        out.append(t)
    return out
if __name__ == '__main__':
    base = sys.argv[1] if len(sys.argv) > 1 else 'out1'
    sup = support_set(base)
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    ents = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size >= 24:
            ents.append(d[c:c + size])
    ents = ents[:25]
    R = [build_tokens(tokenize(e)) for e in ents]
    print('entry 数 %d / 段总数 %d' % (len(ents), sum((len(x) for x in R))))
    TERM = '。．！？!?…―）」』】'

    def build_r(runs, maxgap, maxbox, minlen=2):
        lines = []
        cur = ''
        prev_end = None
        for st, en, txt in runs:
            gap = st - prev_end if prev_end is not None else 0
            prev_end = en
            if not cur:
                cur = txt
                continue
            new = gap >= maxgap or len(cur) >= maxbox or (cur[-1] in TERM and len(cur) >= 5)
            if new:
                lines.append(cur)
                cur = txt
            else:
                cur += txt
        if cur:
            lines.append(cur)
        out = []
        for t in lines:
            t = t.strip()
            if len(t) < minlen:
                continue
            jp = sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959))
            if jp < 1:
                continue
            if any((not (c in sup or c.isascii() or 12288 <= ord(c) <= 12351) for c in t)):
                continue
            out.append(t)
        return out
    print('%6s %6s | %8s %8s %9s %8s' % ('maxgap', 'maxbox', '行数', '平均长', 'LM/字', '总字'))
    best = None
    for maxgap in (8, 12, 16, 20, 25, 30, 40, 60, 100):
        for maxbox in (18, 24, 30, 40, 60):
            L = []
            for runs in R:
                L.extend(build_r(runs, maxgap, maxbox))
            if not L:
                continue
            sc = sum((score(t) * len(t) for t in L)) / sum((len(t) for t in L))
            av = sum((len(t) for t in L)) / len(L)
            print('%6d %6d | %8d %8.2f %9.4f %8d' % (maxgap, maxbox, len(L), av, sc, sum((len(t) for t in L))))
            if best is None or sc > best[0]:
                best = (sc, maxgap, maxbox)
    print('\n最优:', best)
