"""字典代换解码：flag 每 8 token，1=字典项(1B, 展开 2B)，0=字面 1B。
字典 = 0x200 前缀，项 i 位于 prefix[2i-1 .. 2i]。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'
d = open(CAR, 'rb').read()

def decode(body_off, maxout=1024, verbose=False):
    pre = d[body_off - 512:body_off]
    out = bytearray()
    p = body_off
    while len(out) < maxout:
        fl = d[p]
        p += 1
        for t in range(8):
            if fl >> t & 1:
                idx = d[p]
                p += 1
                o = 2 * idx
                out += pre[o:o + 2]
            else:
                out.append(d[p])
                p += 1
    return (bytes(out), p)
for name, off in (('E', 4053505), ('F', 4018689), ('D', 4002305), ('C', 3981825), ('62', 4088321), ('A', 3934721)):
    o, p = decode(off - 1, 96)
    print('%3s %-50r' % (name, o[:50]))
print()
o, _ = decode(4053505 - 1, 256)
print('E out:', o.decode('cp932', 'replace'))
