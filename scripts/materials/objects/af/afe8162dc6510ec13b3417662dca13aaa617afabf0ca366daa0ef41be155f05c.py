raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, re

def scansjis(d):
    try:
        return d.decode('cp932')
    except:
        return None
root = sys.argv[1]
hits = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            d = open(p, 'rb').read()
        except:
            continue
        n = 0
        for m in re.finditer(b'[\\x81-\\x9f\\xe0-\\xef][\\x40-\\x7e\\x80-\\xfc]', d):
            n += 1
        if n > 0:
            hits.append((n, len(d), p))
hits.sort(reverse=True)
for n, ln, p in hits[:25]:
    print(f'{n:8d} {ln:9d}  {p}')
print('total files with sjis-ish:', len(hits))
