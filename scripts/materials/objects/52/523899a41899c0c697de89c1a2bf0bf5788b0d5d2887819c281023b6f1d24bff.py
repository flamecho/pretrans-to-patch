raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import tk_extract as T, glob, collections
HANDLED = set()
c = collections.Counter()
ex = {}
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = T.walk(d)
    TEXT, NAME = T.detect(d, ins)
    if TEXT is None:
        continue
    DBL = TEXT + (240400 - 221708)
    ok = {TEXT, NAME, DBL, 933, 500} | T.EXTRA_TEXT
    ref = collections.defaultdict(set)
    for o, ic, op, np_, ln, ps in ins:
        for p in ps:
            ref[p].add(op)
    for p, ops in ref.items():
        t = T.rec(d, p)
        if not (t and T.JP.search(t)):
            continue
        if ops & ok:
            continue
        k = tuple(sorted(ops))
        c[k] += 1
        ex.setdefault(k, (f.split(chr(92))[-1], hex(p), t[:40]))
print('records only referenced by unhandled ops:', sum(c.values()))
for k, v in c.most_common(10):
    print(v, [hex(x) for x in k], ex[k])
