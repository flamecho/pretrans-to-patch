raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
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
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
res = {}
for ei, e in enumerate(E):
    n = len(e)
    runs = []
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
            runs.append((j, i, ''.join(s)))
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
                runs.append((j, i, ''.join(s)))
                continue
            except:
                pass
        i += 1
    res[ei] = (e, runs)
gl = Counter()
content = Counter()
tot = 0
for ei, (e, runs) in res.items():
    for k in range(len(runs) - 1):
        g = e[runs[k][1]:runs[k + 1][0]]
        gl[len(g)] += 1
        tot += 1
        if len(g) <= 6:
            content[g.hex()] += 1
print('相邻文本段间隔数:', tot)
print('间隔长度分布:', sorted(gl.items())[:22])
print()
print('短间隔(<=6B) top 30:')
for g, v in content.most_common(30):
    b = bytes.fromhex(g)
    asc = ''.join((chr(x) if 32 <= x < 127 else '.' for x in b))
    print('   %-14s %-8s %d' % (g, asc, v))
print()
shown = 0
for ei, (e, runs) in res.items():
    for k in range(len(runs) - 1):
        g = e[runs[k][1]:runs[k + 1][0]]
        if len(runs[k][2]) >= 6 and len(g) <= 8:
            print('  e%-3d [%s] %-24s GAP=%s -> %s' % (ei, runs[k][2][:24], '', g.hex(' '), runs[k + 1][2][:16]))
            shown += 1
        if shown >= 30:
            break
    if shown >= 30:
        break
