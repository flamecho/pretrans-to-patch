raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys
p = sys.argv[1]
d = open(p, 'rb').read()
pat = re.compile(b'(?:[\\x20-\\x7e\\x81-\\x9f\\xe0-\\xfc][\\x40-\\x7e\\x80-\\xfc])+')
seen = set()
out = []
for m in re.finditer(b'[\\x20-\\x7e]{4,}|(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\xfc]){2,}', d):
    b = m.group()
    try:
        t = b.decode('cp932')
    except:
        continue
    if not re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', t):
        continue
    if t in seen:
        continue
    seen.add(t)
    out.append((m.start(), t))
print(len(out))
for off, t in out[:int(sys.argv[2]) if len(sys.argv) > 2 else 60]:
    print(hex(off), repr(t[:60]))
