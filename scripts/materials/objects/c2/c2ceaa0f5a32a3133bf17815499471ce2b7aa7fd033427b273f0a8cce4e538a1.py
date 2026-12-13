raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
agg = collections.Counter()
ex = {}
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        ts = [lib.rec(d, p) for p in ps]
        n = sum((1 for t in ts if t and lib.JP.search(t)))
        if n >= 2 and np_ >= 3:
            agg[ic, op, np_, n] += 1
            ex.setdefault((ic, op, np_, n), (f.split('\\')[-1], hex(o), [t for t in ts if t]))
for k, v in agg.most_common(12):
    print(k, v, ex[k])
