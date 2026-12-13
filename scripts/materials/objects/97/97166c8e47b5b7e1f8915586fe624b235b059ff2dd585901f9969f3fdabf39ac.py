"""找最长 SJIS 串 (线性)。"""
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
d = blob[ents[1][1]:ents[1][1] + ents[1][2]]
i = 0
best = (0, '', 0)
while i < len(d) - 1:
    if islead(d[i]) and istrail(d[i + 1]):
        j = i
        chars = []
        while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]):
            try:
                chars.append(d[j:j + 2].decode('cp932'))
            except:
                break
            j += 2
        if len(chars) > len(best[1]):
            best = (i, ''.join(chars), j)
        i = max(j, i + 1)
    else:
        i += 1
print('最长 SJIS 串 @%d len=%d: %r' % (best[0], len(best[1]), best[1]))
s = best[0]
e = best[2]
lo = max(0, s - 64)
hi = min(len(d), e + 64)
print()
for base in range(lo, hi, 16):
    row = d[base:base + 16]
    print('  %-6d %-47s | %s' % (base, ' '.join(('%02x' % b for b in row)), row.decode('cp932', 'replace').replace('\n', '\\n')))
