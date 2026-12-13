raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
P = sys.argv[1]
start = int(sys.argv[2], 0)
cnt = int(sys.argv[3]) if len(sys.argv) > 3 else 400
D = bytes((b ^ 255 for b in open(P, 'rb').read()))
L = len(D)
o = start
for i in range(cnt):
    j = o
    while j < L and D[j] != 0:
        j += 1
    try:
        t = D[o:j].decode('cp932')
    except UnicodeDecodeError:
        t = '<UNDEC>'
    print('%3d %06x %r' % (i, o, t))
    o = (j + 1 + 3) // 4 * 4
