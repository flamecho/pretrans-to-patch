"""逐 entry 诊断: 文本密度 / 可读比例"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections, io, json
import extract_final2 as E
base = sys.argv[1] if len(sys.argv) > 1 else 'out2'
names = None
p = os.path.join(base, 'event', 'eventFileListTbl.dat')
if os.path.exists(p):
    d = open(p, 'rb').read()
    names = [d[i:i + 64].rstrip(b'\x00').decode('cp932', 'replace') for i in range(0, len(d), 64)]
ents = E.entries(base)
lm = json.load(open('lm3.json', encoding='utf-8'))
BI = dict(lm['bi'])
kallow, _, _ = E.kana_hitrate(base, BI, 0.45)
rows = []
for i, e in enumerate(ents):
    R = E.build_tokens(E.tokenize(e, kallow))
    tot = sum((len(t) for st, en, t in R))
    hit = 0
    nn = 0
    for st, en, t in R:
        for j, c in enumerate(t):
            if len(t) < 2:
                continue
            nn += 1
            p1 = t[j - 1] if j > 0 else None
            q = t[j + 1] if j + 1 < len(t) else None
            if p1 and BI.get(p1 + c, 0) > 0 or (q and BI.get(c + q, 0) > 0):
                hit += 1
    rate = hit / nn if nn else 0
    rows.append((rate, i, len(e), len(R), tot, names[i] if names else ''))
rows.sort()
print('%-5s %9s %6s %7s %7s  %s' % ('entry', 'size', '段数', '字数', '可读率', 'name'))
for rate, i, sz, nr, tot, nm in rows[:20]:
    print('%-5d %9d %6d %7d %7.3f  %s' % (i, sz, nr, tot, rate, nm))
print('  ... (最差 20)')
print()
print('最好的 10:')
for rate, i, sz, nr, tot, nm in rows[-10:]:
    print('%-5d %9d %6d %7d %7.3f  %s' % (i, sz, nr, tot, rate, nm))
tot_ch = sum((r[4] for r in rows))
print('\n总字数', tot_ch, ' 加权可读率 %.3f' % (sum((r[4] * r[0] for r in rows)) / tot_ch))
c = collections.Counter()
for rate, i, sz, nr, tot, nm in rows:
    c[nm.split('/')[1] if '/' in nm else '?'] += tot
print('按分类字数:', dict(c))
