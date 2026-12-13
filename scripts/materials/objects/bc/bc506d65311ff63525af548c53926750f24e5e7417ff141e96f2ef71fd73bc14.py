raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
p = 'story/SCRIPT/0.DAT'
d = open(p, 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]
i = d.find(b'CODE_START_')
for start in (i + 12, i + 24):
    print('=== start', hex(start))
    o = start
    n = 0
    bad = 0
    while o + 16 <= len(d) and n < 12:
        ic, op, np_, ln = (u(o), u(o + 4), u(o + 8), u(o + 12))
        print(' %04x ic=%d op=%#x np=%d len=%#x' % (o, ic, op, np_, ln))
        if ln < 16 or o + ln > len(d) or np_ > 20:
            print('  BAD')
            break
        o += ln
        n += 1
