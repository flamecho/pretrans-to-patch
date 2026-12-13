raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, re
pat = re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\x7e\\x80-\\xfc]|[\\x40-\\x7e]|[\\xa1-\\xdf])+')

def jp_run(d):
    best = 0
    cnt = 0
    for m in pat.finditer(d):
        s = m.group()
        try:
            t = s.decode('cp932')
        except:
            continue
        j = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or c in '、。「」『』・ー？！'))
        if j >= 8:
            cnt += j
            best = max(best, j)
    return (cnt, best)
root = sys.argv[1]
lim = int(sys.argv[2]) if len(sys.argv) > 2 else 25
res = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            d = open(p, 'rb').read()
        except:
            continue
        c, b = jp_run(d)
        if c:
            res.append((c, b, len(d), p))
res.sort(reverse=True)
for c, b, ln, p in res[:lim]:
    print(f'jp={c:8d} maxrun={b:5d} size={ln:9d}  {p}')
print('files with jp runs:', len(res))
