raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
seg = collections.Counter()
for f in sorted(glob.glob('story/SCRIPT/*.DAT')):
    d = open(f, 'rb').read()
    ins = lib.walk(d)
    cur = 0
    for x in ins:
        if x[2] in (221708, 221804, 221788) and x[4] > 28:
            cur += 1
        elif x[2] == 500:
            if cur:
                seg[cur] += 1
                cur = 0
        elif x[2] in (221420, 221516, 221640) and cur:
            seg[cur] += 1
            cur = 0
print(sorted(seg.items())[:10])
print('boxes', sum(seg.values()))
