raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
c = collections.Counter()
ex = []
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        if op != 933:
            continue
        ts = [lib.rec(d, p) for p in ps]
        c[len(ps), tuple(('T' if t and lib.JP.search(t) else '_' if not t else 'x' for t in ts))] += 1
        if len(ex) < 8:
            ex.append((f.split('\\')[-1], hex(o), [repr(t) for t in ts]))
for k, v in c.most_common(10):
    print(k, v)
for e in ex:
    print(e)
