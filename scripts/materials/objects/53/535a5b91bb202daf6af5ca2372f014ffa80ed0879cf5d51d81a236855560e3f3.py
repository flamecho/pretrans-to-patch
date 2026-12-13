raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, collections, sys
HDR = re.compile(b'\\x03[0-9A-F]{20}\\x00[0-9A-F]{3},')

def lines_of(p):
    d = open(p, 'rb').read()
    d2 = HDR.sub(b'', d)
    out = []
    for ln in d2.split(b'\r'):
        if not ln:
            continue
        if ln[0:1] in (b'.', b'*') and (not re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', ln)):
            out.append(ln.decode('cp932', 'replace'))
    return out
names = collections.Counter()
spacepos = collections.Counter()
samples = []
for p in sys.argv[1:]:
    for l in lines_of(p):
        if l.lower().startswith('.mes '):
            body = l.split(' ', 2)[2] if l.count(' ') >= 2 else ''
            m = re.match('^【([^】]*)】\\s*', body)
            name = None
            if m:
                name = m.group(1)
                names[name] += 1
                body = body[m.end():]
            col = 0
            for ch in body:
                if ch == ' ':
                    spacepos[col // 1] += 1
                    if len(samples) < 8:
                        samples.append((l[:30], col, body[max(0, col - 6):col + 8]))
                    col += 1
                else:
                    col += 1
print('names', names.most_common(30))
print('space cols top', spacepos.most_common(10))
for s in samples:
    print(s)
