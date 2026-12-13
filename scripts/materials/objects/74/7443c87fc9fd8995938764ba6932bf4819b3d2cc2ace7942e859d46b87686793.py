raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re
d = open(sys.argv[1], 'rb').read()
pat = re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\x7e\\x80-\\xfc]|[\\x40-\\x7e]|[\\xa1-\\xdf])+')
out = []
for m in pat.finditer(d):
    s = m.group()
    try:
        t = s.decode('cp932')
    except:
        continue
    j = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    if j >= 6 and len(t) < 400:
        out.append((m.start(), t))
for off, t in out[:60]:
    print(hex(off), repr(t)[:160])
print('total', len(out))
