"""扫 STCM2L 字符串记录 [a][L/4][1][L][utf8]，报前若干条与偏移。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, re
A4 = lambda n: n + 3 & ~3
jp = re.compile('[ぁ-んァ-ヶ一-龯]')

def scan(d, lim=40):
    out = []
    o = 0
    n = len(d)
    while o + 16 <= n:
        a, l4, one, L = struct.unpack_from('<4I', d, o)
        if one == 1 and L == l4 * 4 and (4 <= L <= 4000) and (o + 16 + L <= n):
            raw = d[o + 16:o + 16 + L]
            if A4(len(raw.rstrip(b'\x00')) + 1) == L:
                try:
                    s = raw.rstrip(b'\x00').decode('utf-8')
                except Exception:
                    s = None
                if s is not None:
                    out.append((o, a, L, s))
                    if len(out) >= lim:
                        break
                    o += 16 + L
                    continue
        o += 4
    return out
d = open(sys.argv[1], 'rb').read()
r = scan(d, int(sys.argv[2]) if len(sys.argv) > 2 else 40)
for o, a, L, s in r:
    print('0x%06x a=%d L=%4d %s' % (o, a, L, s[:60].replace('\n', '\\n')))
print('total shown', len(r))
