raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections, re
c = collections.Counter()
n = 0
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    for o, ic, op, np_, ln, ps in lib.walk(d):
        if op in (221708, 221804, 221788) and ln > 28:
            t = lib.rec(d, ps[0]) or ''
            if re.search('[\\x00-\\x1f]', t):
                n += 1
                if n <= 12:
                    print(repr(t))
print('with ctrl', n)
tot = 0
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    tot += sum((1 for x in lib.walk(d) if x[2] == 500))
print('0x1f4 total', tot)
