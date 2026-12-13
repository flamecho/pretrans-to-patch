raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = lib.walk(d)
for o, ic, op, np_, ln, ps in ins:
    if 241152 <= o <= 241920:
        t = [lib.rec(d, p) for p in ps]
        print('%06x ic=%d op=%#06x np=%d len=%#05x' % (o, ic, op, np_, ln), [x for x in t if x] or ps)
