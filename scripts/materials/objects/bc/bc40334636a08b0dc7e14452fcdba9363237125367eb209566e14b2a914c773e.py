raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import lib, glob
for fn in ['143.DAT', '144.DAT', '207.DAT', '290.DAT', '307.DAT', '390.DAT', '490.DAT', '590.DAT', '701.DAT', '702.DAT', '703.DAT', '704.DAT', '999.DAT', '1000.DAT', '800.DAT', '100.DAT']:
    d = open('story/SCRIPT/' + fn, 'rb').read()
    ins = lib.walk(d)
    ts = []
    for o, ic, op, np_, ln, ps in ins:
        if op in (221708, 221804, 221788) and ln > 28:
            t = lib.rec(d, ps[0])
            if t:
                ts.append(t)
    print('==', fn, len(ts))
    for t in ts[:6]:
        print('   ', repr(t))
