raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re

def txts(d):
    out = []
    for m in re.finditer(b'TXTS', d):
        o = m.start()
        if o + 20 > len(d):
            continue
        size = int.from_bytes(d[o + 4:o + 8], 'big')
        flags = int.from_bytes(d[o + 8:o + 12], 'big')
        tl = int.from_bytes(d[o + 12:o + 16], 'big')
        cnt = int.from_bytes(d[o + 16:o + 20], 'big')
        body = d[o + 20:o + 20 + tl]
        if tl == 0 or tl > 200000:
            continue
        out.append((o, size, flags, tl, cnt, body))
    return out
p = sys.argv[1]
d = open(p, 'rb').read()
for o, size, flags, tl, cnt, body in txts(d)[:int(sys.argv[2]) if len(sys.argv) > 2 else 99]:
    t = body.decode('cp932', 'replace')
    print('---', hex(o), 'size', size, 'flags', flags, 'tl', tl, 'cnt', cnt)
    print(repr(t[:300]))
