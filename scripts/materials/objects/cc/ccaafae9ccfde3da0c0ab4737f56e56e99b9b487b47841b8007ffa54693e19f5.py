"""统计每个字符的 bigram 上下文命中率, 甄别指令字节误判的伪汉字"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections, json, sys
import extract_final2 as E
lm = json.load(open('lm3.json', encoding='utf-8'))
BI = dict(lm['bi'])
base = sys.argv[1] if len(sys.argv) > 1 else 'out1'
ents = E.entries(base)
R = [E.build_tokens(E.tokenize(e)) for e in ents]
seg = []
for runs in R:
    for st, en, t in runs:
        seg.append(t)
freq = collections.Counter()
hit = collections.Counter()
for t in seg:
    n = len(t)
    for i, c in enumerate(t):
        freq[c] += 1
        p = t[i - 1] if i > 0 else None
        q = t[i + 1] if i + 1 < n else None
        ok = False
        if p and BI.get(p + c, 0) > 0:
            ok = True
        if q and BI.get(c + q, 0) > 0:
            ok = True
        if ok:
            hit[c] += 1
rows = []
for c, n in freq.items():
    if n < 2:
        continue
    rows.append((hit[c] / n, n, hit[c], c))
rows.sort()
print('%-4s %-8s %5s %5s %6s' % ('字', 'cp932', '次数', '命中', '命中率'))
for r, n, h, c in rows[:45]:
    try:
        b = c.encode('cp932').hex()
    except Exception:
        b = '-'
    print('%-4s %-8s %5d %5d %6.2f' % (c, b, n, h, r))
print()
print('对照 - 命中率最高的字:')
for r, n, h, c in rows[-12:]:
    print('   %-4s %5d %5d %6.2f' % (c, n, h, r))
print()
for c in '酋煖貎躑鯨怦條驍謔刹攘頷綺':
    if c in freq:
        print('   %s freq=%d hit=%d rate=%.2f' % (c, freq[c], hit[c], hit[c] / freq[c]))
