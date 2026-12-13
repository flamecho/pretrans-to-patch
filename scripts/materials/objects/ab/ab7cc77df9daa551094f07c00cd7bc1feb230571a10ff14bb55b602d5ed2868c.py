raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, zlib, sys

def jp(b):
    try:
        t = b.decode('cp932')
    except:
        return (0, '')
    j = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    return (j, t)
fn = sys.argv[1]
d = open(fn, 'rb').read()
hits = []
n = 0
for m in re.finditer(b'\\x78[\\x01\\x9c\\xda]', d):
    i = m.start()
    try:
        o = zlib.decompressobj().decompress(d[i:])
    except Exception:
        continue
    if len(o) < 300:
        continue
    n += 1
    j, t = jp(o)
    if j > 100:
        hits.append((j, i, len(o), t[:200]))
        if len(hits) >= 20:
            break
print('zlib streams decompressed OK:', n, 'text-hits', len(hits))
for h in hits[:20]:
    print('  jp=%d off=%#x len=%d %r' % (h[0], h[1], h[2], h[3]))
