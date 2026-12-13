raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = lib.walk(d)
TEXT, NAME = (221708, 221420)
hits = [(i, x) for i, x in enumerate(ins) if x[2] == TEXT and x[4] > 28 and ('「' in (lib.rec(d, x[5][0]) or ''))]
print('dialogue texts', len(hits))
i0 = hits[0][0]
for i in ins[i0 - 10:i0 + 26]:
    o, ic, op, np_, ln, ps = i
    t = lib.rec(d, ps[0]) if ps else None
    print('%06x ic=%d op=%#06x np=%d len=%#05x %s' % (o, ic, op, np_, ln, '|' + t + '|' if t else ps))
