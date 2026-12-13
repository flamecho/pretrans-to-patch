raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys, collections
HDR = re.compile(b'\\x03[0-9A-F]{20}\\x00[0-9A-F]{3},')

def lines_of(p):
    d = open(p, 'rb').read()
    mid = 0
    for m in HDR.finditer(d):
        if m.start() > 0 and d[m.start() - 1] != 13:
            mid += 1
    d2 = HDR.sub(b'', d)
    out = []
    for ln in d2.split(b'\r'):
        if not ln:
            continue
        if ln[0:1] in (b'.', b'*') and (not re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', ln)):
            out.append(ln.decode('cp932', 'replace'))
    return (out, mid, len(d))
for p in sys.argv[1:]:
    ls, mid, sz = lines_of(p)
    c = collections.Counter((l.split(' ')[0].lower() for l in ls))
    print('====', p, sz, 'lines', len(ls), 'midheaders', mid)
    print('  ', c.most_common(30))
    mes = [l for l in ls if l.lower().startswith('.mes ')]
    print('   MES', len(mes))
    badname = [l for l in mes if '【' not in l]
    print('   无【】的MES', len(badname))
    for l in badname[:5]:
        print('      ', l[:80])
    sel = [l for l in ls if l.lower().startswith('.select ')]
    for l in sel[:3]:
        print('   SEL', l[:100])
