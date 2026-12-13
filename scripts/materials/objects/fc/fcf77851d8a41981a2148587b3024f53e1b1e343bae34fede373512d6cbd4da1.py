raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]

def ent(i):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    return d[c:c + (a & 2147483647)]
e = ent(1)
for pat_s in ['長賊', '御所', '昨日から', '京が燃え']:
    pat = pat_s.encode('cp932')
    k = e.find(pat)
    print('###', pat_s, '@', k)
    if k >= 0:
        s = max(0, k - 16)
        t = min(len(e), k + 70)
        print('   ', e[s:t].hex(' '))
        seg = e[s:t]
        LEAD = lambda c: 129 <= c <= 159 or 224 <= 252
        out = []
        i = 0
        while i < len(seg) - 1:
            a, b = (seg[i], seg[i + 1])
            if (129 <= a <= 159 or 224 <= a <= 252) and 64 <= b <= 252 and (b != 127):
                try:
                    out.append(bytes([a, b]).decode('cp932'))
                    i += 2
                    continue
                except:
                    pass
            if 160 <= a <= 223 and a & 15 not in (12, 13):
                out.append('<%s>' % bytes([130, a]).decode('cp932'))
                i += 1
                continue
            out.append('[%02x]' % a)
            i += 1
        print('   ->', ''.join(out))
    print()
