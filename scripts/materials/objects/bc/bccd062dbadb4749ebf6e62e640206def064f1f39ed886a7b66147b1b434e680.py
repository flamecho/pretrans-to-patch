raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, re
blob = open(sys.argv[1], 'rb').read()
pat = sys.argv[2].encode('cp932')
idx = 0
cnt = 0
while True:
    p = blob.find(pat, idx)
    if p < 0:
        break
    pre = blob[max(0, p - 24):p]
    post = blob[p:p + 24]
    print('@%d PRE=%s POST=%s' % (p, pre.hex(), post.hex()))
    cnt += 1
    idx = p + 1
    if cnt >= 8:
        break
print('total', cnt)
