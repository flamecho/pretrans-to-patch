raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob
for fn in ['0.DAT', '1.DAT', '2.DAT', '3.DAT', '4.DAT', '5.DAT', '690.DAT']:
    d = open('story/SCRIPT/' + fn, 'rb').read()
    ins = lib.walk(d)
    seen = set()
    print('==', fn, len(ins))
    for o, ic, op, np_, ln, ps in ins:
        ts = [lib.rec(d, p) for p in ps]
        j = [t for t in ts if t and lib.JP.search(t)]
        if j:
            k = tuple(j)
            if k in seen:
                continue
            seen.add(k)
            print('  ', hex(op), j[:4])
