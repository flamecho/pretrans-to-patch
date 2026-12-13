"""在 event.enc 中定位一段"明显是台词"的原始字节, 逐字节解读结构。
策略: 找含长串 SJIS 假名/汉字的区域并打印。"""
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
d = blob[ents[1][1]:ents[1][1] + ents[1][2]]

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
best = None
i = 0
while i < len(d):
    if islead(d[i]) and i + 1 < len(d) and istrail(d[i + 1]):
        j = i
        s = []
        while j < len(d):
            if islead(d[j]) and j + 1 < len(d) and istrail(d[j + 1]):
                try:
                    s.append(d[j:j + 2].decode('cp932'))
                    j += 2
                    continue
                except:
                    break
            break
        if best is None or len(s) > len(best[1]):
            best = (i, ''.join(s), j)
        i = j
    else:
        i += 1
print('最长 SJIS 串 @%d: %r' % (best[0], best[1]))
print()
s = best[0]
e = best[2]
print('=== 原始字节 %d..%d ===' % (max(0, s - 80), min(len(d), e + 80)))
for base in range(max(0, s - 80), min(len(d), e + 80), 16):
    row = d[base:base + 16]
    txt = row.decode('cp932', 'replace')
    print('  %-6d %-47s | %s' % (base, ' '.join(('%02x' % b for b in row)), txt.replace('\n', '\\n')))
