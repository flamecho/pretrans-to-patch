raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
u = lambda d, o: struct.unpack_from('<I', d, o)[0]
d = open('story/SCRIPT/104.DAT', 'rb').read()
i = d.find(b'CODE_START_')
o = i + 12
n = 0
prev = o
while o + 16 <= len(d):
    ic, op, np_, ln = (u(d, o), u(d, o + 4), u(d, o + 8), u(d, o + 12))
    if ln < 16 or o + ln > len(d) or np_ > 16:
        print('STOP at', hex(o), 'ic', ic, 'op', hex(op), 'np', np_, 'len', hex(ln))
        break
    prev = o
    o += ln
    n += 1
print('n', n, 'end', hex(o), 'filesize', hex(len(d)))
print('0x8d890 inside?', prev > 579728)
