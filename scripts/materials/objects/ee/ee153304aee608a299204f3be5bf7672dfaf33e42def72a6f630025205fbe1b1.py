"""对 0xA0..0xDF 每个候选单字节假名, 用 bigram 命中率 + 频次 判定真假"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections, json, sys, io
src = io.open('extract_final2.py', encoding='utf-8').read()
s2 = src.replace('if (b & 0x0F) not in (0xC, 0xD)', 'if True').replace('def main(base, outpath', 'def _unused(base, outpath')
io.open('_nocd2.py', 'w', encoding='utf-8').write(s2)
import importlib
V = importlib.import_module('_nocd2')
lm = json.load(open('lm3.json', encoding='utf-8'))
BI = dict(lm['bi'])
UNI = dict(lm['uni'])
base = sys.argv[1] if len(sys.argv) > 1 else 'out1'
ents = V.entries(base)
R = [V.build_tokens(V.tokenize(e)) for e in ents]
seg = [t for runs in R for st, en, t in runs]
freq = collections.Counter()
hit = collections.Counter()
for t in seg:
    n = len(t)
    for i, c in enumerate(t):
        freq[c] += 1
        p = t[i - 1] if i > 0 else None
        q = t[i + 1] if i + 1 < n else None
        if p and BI.get(p + c, 0) > 0 or (q and BI.get(c + q, 0) > 0):
            hit[c] += 1
print('%-4s %-5s %8s %8s %7s' % ('假名', 'byte', '频次', '命中', '命中率'))
rows = []
for b in range(160, 224):
    try:
        c = bytes([130, b]).decode('cp932')
    except Exception:
        continue
    n = freq.get(c, 0)
    h = hit.get(c, 0)
    r = h / n if n else 0
    rows.append((b, c, n, h, r))
rows.sort(key=lambda x: -x[4])
for b, c, n, h, r in rows:
    flag = '  <== ?C/?D 被排除者' if b & 15 in (12, 13) else ''
    print('%-4s 0x%02x  %8d %8d %7.3f%s' % (c, b, n, h, r, flag))
