raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib
d = open('story/SCRIPT/102.DAT', 'rb').read()
ins = lib.walk(d)
for k, x in enumerate(ins):
    if x[2] == 240400 and x[0] > 430080:
        for j in ins[k - 3:k + 8]:
            t = [lib.rec(d, p) for p in j[5]]
            print('%06x ic=%d op=%#08x np=%d len=%#05x' % (j[0], j[1], j[2], j[3], j[4]), [repr(y) for y in t if y] or j[5])
        break
