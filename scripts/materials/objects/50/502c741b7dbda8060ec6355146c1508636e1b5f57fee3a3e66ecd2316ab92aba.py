raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        return bytes([a, b]).decode('cp932')
    except:
        return None
KANA = set((b for b in range(160, 224) if b & 15 not in (12, 13)))

def runs_of(e):
    n = len(e)
    out = []
    i = 0
    while i < n - 1:
        ch = sjis(e[i], e[i + 1])
        if ch:
            j = i
            s = [ch]
            i += 2
            while i < n - 1:
                c2 = sjis(e[i], e[i + 1])
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except:
                        pass
                break
            out.append((j, i, ''.join(s)))
            continue
        if e[i] in KANA:
            try:
                k = bytes([130, e[i]]).decode('cp932')
                j = i
                s = [k]
                i += 1
                while i < n:
                    c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                    if c2:
                        s.append(c2)
                        i += 2
                        continue
                    if e[i] in KANA:
                        try:
                            s.append(bytes([130, e[i]]).decode('cp932'))
                            i += 1
                            continue
                        except:
                            pass
                    break
                out.append((j, i, ''.join(s)))
                continue
            except:
                pass
        i += 1
    return out
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
for want in (0, 1):
    o = 16 + want * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    e = d[c:c + (a & 2147483647)]
    R = runs_of(e)
    print('=== entry %d  段数=%d ===' % (want, len(R)))
    for k in range(min(len(R), 60)):
        g = e[R[k][1]:R[k + 1][0]] if k + 1 < len(R) else b''
        print('  %3d len=%2d gap=%-18s | %s' % (k, len(R[k][2]), g.hex(' '), R[k][2]))
    print()
