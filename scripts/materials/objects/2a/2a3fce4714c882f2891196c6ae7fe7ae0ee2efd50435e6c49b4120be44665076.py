raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys, os
CMD = re.compile(b'^\\.([A-Za-z]+)(?:[ \\t](.*))?$')

def blocks(d):
    lines = d.split(b'\r')
    cur = []
    res = []
    for ln in lines:
        m = CMD.match(ln)
        ok = bool(m) and (not re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', ln))
        if ok:
            cur.append(ln)
        else:
            if len(cur) >= 3:
                res.append(cur)
            cur = []
    if len(cur) >= 3:
        res.append(cur)
    return res
for p in sys.argv[1:]:
    d = open(p, 'rb').read()
    bs = blocks(d)
    print('====', p, 'blocks', len(bs))
    for b in bs[:3]:
        print('   start=', b[0][:40].decode('cp932', 'replace'), 'lines', len(b), 'end=', b[-1][:20].decode('cp932', 'replace'))
