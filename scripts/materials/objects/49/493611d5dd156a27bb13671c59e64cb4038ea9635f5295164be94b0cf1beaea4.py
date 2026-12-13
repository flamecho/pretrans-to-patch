raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json

def jis_to_sjis(r, c):
    if r % 2 == 1:
        s1 = (r + 1) // 2 + 112
        s2 = c + 31
        if s2 >= 127:
            s2 += 1
    else:
        s1 = r // 2 + 112
        s2 = c + 31
        if s2 >= 127:
            s2 += 1
    if s1 >= 161:
        s1 += 64
    return bytes([s1, s2])

def jis2sjis(r, c):
    if r % 2 == 0:
        s1 = r // 2 + 112
    else:
        s1 = (r + 1) // 2 + 112
    if c <= 63:
        s2 = c + 31
    else:
        s2 = c + 32
    if r % 2 == 0:
        s2 += 94
    return bytes([s1, s2])
print('test 16,1:', jis2sjis(16, 1).hex(), '(expect 889f)')
print('test 1,1 :', jis2sjis(1, 1).hex(), '(expect 8140)')
print('test 2,1 :', jis2sjis(2, 1).hex())
jis = []
for r in range(1, 95):
    for c in range(1, 95):
        try:
            ch = jis2sjis(r, c).decode('cp932')
            jis.append((r, c, ch))
        except Exception:
            jis.append((r, c, None))
print('JIS row1 first 20:', [x[2] for x in jis[:20]])
print('JIS row2 first 12:', [x[2] for x in jis[94:106]])
print('JIS row16 first 8:', [x[2] for x in jis[15 * 94:15 * 94 + 8]])
