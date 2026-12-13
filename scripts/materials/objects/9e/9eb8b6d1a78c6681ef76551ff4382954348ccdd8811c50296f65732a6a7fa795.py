raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob, collections
c = collections.Counter()
c2 = collections.Counter()
for f in sorted(glob.glob('story/SCRIPT/*.DAT'))[:40]:
    d = open(f, 'rb').read()
    ins = lib.walk(d)
    tidx = [i for i, x in enumerate(ins) if x[2] in (221708, 221804, 221788) and x[4] > 28]
    for a, b in zip(tidx, tidx[1:]):
        gap = [(x[2], x[3]) for x in ins[a + 1:b]]
        key = tuple(sorted(set((g[0] for g in gap))))
        c[key] += 1
        if not gap:
            c2['EMPTY'] += 1
        else:
            for g in gap:
                c2[g] += 1
print('gap signatures top:')
for k, v in c.most_common(12):
    print('  ', [hex(x) for x in k], v)
print('gap ops:')
for k, v in c2.most_common(15):
    print('  ', hex(k) if isinstance(k, int) else k, v)
