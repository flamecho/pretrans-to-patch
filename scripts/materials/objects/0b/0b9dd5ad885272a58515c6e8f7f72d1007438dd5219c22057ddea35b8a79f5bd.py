raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = lib.walk(d)
    c = collections.Counter()
    for o, ic, op, np_, ln, ps in ins:
        if np_ == 1 and ln > 28 and (ic == 1):
            t = lib.rec(d, ps[0])
            if t and lib.JP.search(t):
                c[op] += 1
    if not c:
        print(f.split('\\')[-1], '– none')
        continue
    txt, n = c.most_common(1)[0]
    names = [op for o, ic, op, np_, ln, ps in ins if ic == 1 and op == txt - 288]
    print('%-10s TEXT=%#08x d=%#05x n=%d NAME ok=%d' % (f.split('\\')[-1], txt, txt - 221708, n, len(names)))
