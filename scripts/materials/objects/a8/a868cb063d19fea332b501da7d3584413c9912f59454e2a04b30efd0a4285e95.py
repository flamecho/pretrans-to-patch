raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import tk_extract as T, glob, collections
tot = 0
unref = []
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = T.walk(d)
    refs = set()
    for o, ic, op, np_, ln, ps in ins:
        for p in ps:
            refs.add(p)
    for p in range(0, len(d) - 16, 4):
        t = T.rec(d, p)
        if t and T.JP.search(t) and (p not in refs):
            unref.append((f.split(chr(92))[-1], hex(p), t[:50]))
            tot += 1
print('unreferenced jp records', tot)
c = collections.Counter((x[2] for x in unref))
for k, v in c.most_common(25):
    print(v, repr(k))
