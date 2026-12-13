raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import glob, os, sys

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def sjis_of(code):
    v = code + 286
    return (v >> 8 & 255, v & 255)

def dec(code):
    hi, lo = sjis_of(code)
    try:
        ch = bytes([hi, lo]).decode('cp932')
        if len(ch) == 1:
            return ch
    except Exception:
        pass
    return None
fn = sys.argv[1]
d = open(fn, 'rb').read()
msgs = []
i = 0
n = len(d)
while i < n - 2:
    if d[i + 1] == 254 and d[i] <= 15 and (d[i + 2] in (0, 2)):
        p = i + 3
        cur = []
        while p < n:
            b = d[p]
            if is_lead(b) and p + 1 < n:
                cur.append(b << 8 | d[p + 1])
                p += 2
            elif b == 10:
                if p + 2 < n and d[p + 1] == 0 and (d[p + 2] == 0):
                    p += 3
                    break
                cur.append(10)
                p += 1
            else:
                break
        if cur:
            msgs.append(cur)
        i = p
    else:
        i += 1
for m in msgs:
    s = ''
    for c in m:
        if c == 10:
            s += '\n    '
            continue
        ch = dec(c)
        s += ch if ch else '<%04x>' % c
    print(s)
