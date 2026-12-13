raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, re, collections
u = lib.U
mac = collections.Counter()
ops = collections.Counter()
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = lib.walk(d)
    for o, ic, op, np_, ln, ps in ins:
        if op == 221708 and ln > 28:
            t = lib.rec(d, ps[0])
            if t:
                for m in re.findall('#[A-Za-z]+\\[[^\\]]*\\]', t):
                    mac[m] += 1
        if ic == 1:
            ops[op] += 1
print('macros', mac.most_common(20))
