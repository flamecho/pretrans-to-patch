raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = lib.walk(d)
TEXT = 221708
tl = [(i, x) for i, x in enumerate(ins) if x[2] == TEXT and x[4] > 28]
print('n', len(tl))
for i, x in tl[-12:]:
    print('%06x' % x[0], repr(lib.rec(d, x[5][0])))
print('---- context of last ----')
i0 = tl[-6][0]
for i in ins[i0 - 14:i0 + 8]:
    o, ic, op, np_, ln, ps = i
    t = lib.rec(d, ps[0]) if ps else None
    print('%06x ic=%d op=%#06x np=%d len=%#05x %s' % (o, ic, op, np_, ln, '|' + t + '|' if t else ps))
