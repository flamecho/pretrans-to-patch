raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = lib.walk(d)
for k, (o, ic, op, np_, ln, ps) in enumerate(ins):
    if op == 933:
        for j in ins[k - 6:k + 10]:
            t = [lib.rec(d, p) for p in j[5]]
            print('%06x ic=%d op=%#06x np=%d len=%#05x' % (j[0], j[1], j[2], j[3], j[4]), [x for x in t if x], j[5] if not any(t) else '')
        print('....')
        break
