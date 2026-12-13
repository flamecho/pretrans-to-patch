raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
p = 'story/SCRIPT/0.DAT'
d = open(p, 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]
i = d.find(b'CODE_START_')
o = i + 12
for k in range(8):
    ic, op, np_, ln = (u(o), u(o + 4), u(o + 8), u(o + 12))
    ps = [(u(o + 16 + 12 * j), u(o + 20 + 12 * j), u(o + 24 + 12 * j)) for j in range(np_)]
    data = d[o + 16 + 12 * np_:o + ln]
    print('%04x ic=%d op=%#x np=%d len=%#x params=%s' % (o, ic, op, np_, ln, ps))
    print('   data:', data[:64].hex())
    print('   cp932:', repr(data[:64].decode('cp932', 'replace')))
    o += ln
