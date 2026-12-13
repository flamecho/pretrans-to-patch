raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
agg = collections.defaultdict(lambda: [0, 0])
ex = {}
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        ts = [lib.rec(d, p) for p in ps]
        hit = [t for t in ts if t and lib.JP.search(t)]
        if not hit:
            continue
        k = (ic, op, np_, sum((1 for t in ts if t and lib.JP.search(t))))
        agg[k][0] += 1
        agg[k][1] += len(hit)
        if k not in ex:
            ex[k] = (f.split('\\')[-1], hex(o), hit[:5])
for k, v in sorted(agg.items(), key=lambda kv: -kv[1][0])[:25]:
    print(k, 'ins=%d jps=%d' % tuple(v), ex[k])
