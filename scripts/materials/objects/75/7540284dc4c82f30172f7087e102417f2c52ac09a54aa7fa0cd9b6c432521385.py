raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
from dirparse import parse
d, codec, ents = parse(sys.argv[1])
idx = int(sys.argv[2])
e = ents[idx]
print(e)
t, ln, off = (e[0], e[1], e[2])
chunk = d[off:off + 8 + ln]
for i in range(0, min(len(chunk), 400), 16):
    b = chunk[i:i + 16]
    print('%06x  %-48s %s' % (i, ' '.join(('%02x' % x for x in b)), ''.join((chr(x) if 32 <= x < 127 else '.' for x in b))))
