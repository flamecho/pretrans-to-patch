raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
from dirparse import parse
d, codec, ents = parse(sys.argv[1])
idx = int(sys.argv[2])
t, ln, off, fl, lk = ents[idx]
p = d[off + 8:off + 8 + ln]
print('chunk', t, 'len', ln, 'nul-count', p.count(b'\x00'))
segs = p.split(b'\x00')
for i, s in enumerate(segs):
    if not s:
        continue
    txt = s.decode('cp932', 'replace')
    head = txt[:50].replace('\r', '\\r').replace('\n', '\\n')
    tail = txt[-30:].replace('\r', '\\r').replace('\n', '\\n')
    print('[%d] len=%d off=0x%x |%s| ... |%s|' % (i, len(s), 0, head, tail))
