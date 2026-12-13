raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
u = lambda d, o: struct.unpack_from('<I', d, o)[0]
d = open('story/SCRIPT/104.DAT', 'rb').read()
i = d.find(b'CODE_START_')
o = i + 12
c = collections.Counter()
while o + 16 <= len(d):
    ic, op, np_, ln = (u(d, o), u(d, o + 4), u(d, o + 8), u(d, o + 12))
    if ln < 16 or o + ln > len(d) or np_ > 16:
        break
    if op == 221708:
        c[ic, np_, ln > 16 + 12 * np_] += 1
    o += ln
print('0x3620c variants:', c)
o = i + 12
c2 = collections.Counter()
while o + 16 <= len(d):
    ic, op, np_, ln = (u(d, o), u(d, o + 4), u(d, o + 8), u(d, o + 12))
    if ln < 16 or o + ln > len(d) or np_ > 16:
        break
    if op == 221420:
        c2[ic, np_, ln > 16 + 12 * np_] += 1
    o += ln
print('0x360ec variants:', c2)
