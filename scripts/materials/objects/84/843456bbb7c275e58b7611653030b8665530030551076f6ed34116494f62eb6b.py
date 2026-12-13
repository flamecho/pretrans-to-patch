raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys
d = open(sys.argv[1], 'rb').read()
seen = set()
for m in re.finditer(b'[\\x20-\\x7e]{6,}', d):
    s = m.group().decode('latin1')
    if s in seen:
        continue
    seen.add(s)
    letters = sum((c.isalpha() for c in s))
    if letters < len(s) * 0.5:
        continue
    if re.search('[a-z]{3,}[ _/\\.][a-z]{2,}', s, re.I) or re.search('[a-z]{5,}', s):
        print(hex(m.start()), s)
