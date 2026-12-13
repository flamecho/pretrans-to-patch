"""核验确证片段: 找到 '置い' 附近的原始字节, 精确对照。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))
targets = [b'\x92u\x82\xa2']
anchors = {'すみません': None}
pat = 'すみ'.encode('cp932')
pat2 = 'ありがとう'.encode('cp932')
pat3 = 'よろしく'.encode('cp932')
for name, pat in [('すみ', pat), ('ありがとう', pat2), ('よろしく', pat3)]:
    locs = []
    for kk, C, sz in ents:
        d = blob[C:C + sz]
        j = 0
        while True:
            f = d.find(pat, j)
            if f < 0:
                break
            locs.append((kk, f, d))
            j = f + 1
    print('=== %s: %d 处 ===' % (name, len(locs)))
    for kk, f, d in locs[:3]:
        lo = max(0, f - 6)
        hi = min(len(d), f + 40)
        raw = d[lo:hi]
        print('  e%d @%d  %s' % (kk, f, ' '.join(('%02x' % b for b in raw))))
        print('         (%s)' % raw.decode('cp932', 'replace'))
    print()
