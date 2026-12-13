raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
src = sys.argv[1]
dst = sys.argv[2]
n = os.path.getsize(src) // 2352
with open(src, 'rb') as fi, open(dst, 'wb') as fo:
    for i in range(n):
        s = fi.read(2352)
        if len(s) < 2352:
            break
        mode = s[15]
        off = 16 if mode == 1 else 24
        fo.write(s[off:off + 2048])
print('sectors', n, 'size', os.path.getsize(dst))
