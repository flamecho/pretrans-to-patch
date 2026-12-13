"""按 entry 统计 SJIS 占比, 判断是否存在 SJIS 模式 / 编码模式两类。"""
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

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def which(off):
    for k, C, sz in ents:
        if C <= off < C + sz:
            return (k, off - C)
    return (None, None)
for o in (3429, 484328, 1401976):
    print('offset %d 属于 entry %s (+%s)' % (o, *which(o)))
print()
print('%-5s %-9s %-8s %-8s' % ('idx', 'size', 'SJIS%', '80-9F%'))
for k, C, sz in ents[:40]:
    d = blob[C:C + sz]
    i = 0
    s = 0
    tot = 0
    while i < len(d):
        if islead(d[i]) and i + 1 < len(d) and istrail(d[i + 1]):
            s += 2
            i += 2
        else:
            i += 1
        tot += 1
    print('%-5d %-9d %-8.1f' % (k, sz, 100 * s / sz))
