raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, struct
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = lib.walk(d)
TEXT, NAME = (221708, 221420)
idx = [i for i, x in enumerate(ins) if x[2] == TEXT and x[4] > 28]
print('inline texts', len(idx))
for i in ins[idx[0] - 12:idx[0] + 30]:
    o, ic, op, np_, ln, ps = i
    t = lib.rec(d, ps[0]) if ps else None
    print('%06x ic=%d op=%#06x np=%d len=%#05x %s' % (o, ic, op, np_, ln, '|' + t.replace(chr(10), '\\n') + '|' if t else ps))
