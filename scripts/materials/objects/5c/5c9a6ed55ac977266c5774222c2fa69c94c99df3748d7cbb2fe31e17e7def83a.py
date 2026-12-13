raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re
d = open(sys.argv[1], 'rb').read()
minlen = int(sys.argv[2]) if len(sys.argv) > 2 else 6
for m in re.finditer(b'[\\x20-\\x7e]{%d,}' % minlen, d):
    print(hex(m.start()), 'A', m.group().decode('latin1'))
pat = re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\x7e\\x80-\\xfc]|[\\x40-\\x7e]){%d,}' % minlen)
for m in pat.finditer(d):
    s = m.group()
    try:
        t = s.decode('cp932')
    except:
        continue
    j = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    if j >= minlen // 2:
        print(hex(m.start()), 'J', t)
