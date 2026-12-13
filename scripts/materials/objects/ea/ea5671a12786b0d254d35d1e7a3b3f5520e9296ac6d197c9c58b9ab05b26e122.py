"""
统计: 真文本 trail 字节分布 vs 指令区字节分布
用贝叶斯判据甄别 "指令字节被误合成 2 字节 SJIS" 的伪汉字
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections, struct, sys
import extract_final2 as E
base = sys.argv[1] if len(sys.argv) > 1 else 'out1'
ents = E.entries(base)
R = [E.build_tokens(E.tokenize(e)) for e in ents]
text_trail = collections.Counter()
opbytes = collections.Counter()
n_text = 0
n_op = 0
for e, runs in zip(ents, R):
    for i, (st, en, t) in enumerate(runs):
        if len(t) >= 8:
            for c in t:
                try:
                    b = c.encode('cp932')
                except Exception:
                    continue
                if len(b) == 2:
                    text_trail[b[1]] += 1
                    n_text += 1
    for i in range(1, len(runs)):
        g = e[runs[i - 1][1]:runs[i][0]]
        if 0 < len(g) <= 40:
            for x in g:
                opbytes[x] += 1
                n_op += 1
print('真文本 trail 样本 %d / 指令区样本 %d' % (n_text, n_op))
V = 256
pt = [0.0] * V
po = [0.0] * V
for b in range(V):
    pt[b] = (text_trail[b] + 0.5) / (n_text + 0.5 * V)
    po[b] = (opbytes[b] + 0.5) / (n_op + 0.5 * V)
import math
rows = []
for b in range(V):
    rows.append((math.log(po[b]) - math.log(pt[b]), b, text_trail[b], opbytes[b]))
rows.sort(reverse=True)
print('\n%-4s %8s %8s %8s   (越大越像指令字节)' % ('byte', 'text', 'op', 'logOR'))
for r, b, tt, oo in rows[:40]:
    print('%02x   %8d %8d %8.2f' % (b, tt, oo, r))
print('\n--- 判据: log(po/pt) > 1.0 的字节 ---')
SEL = [b for r, b, tt, oo in rows if r > 1.0]
print(len(SEL), [hex(x) for x in sorted(SEL)])
