"""对齐打印 entry12: [gap hex] TEXT [gap hex] TEXT ..."""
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

def align(kk):
    C, sz = (ents[kk][1], ents[kk][2])
    d = blob[C:C + sz]
    i = 0
    segs = []
    cur_gap = bytearray()
    while i < len(d):
        c = d[i]
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            j = i
            ch = []
            while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]) and (j - i < 200):
                try:
                    ch.append(d[j:j + 2].decode('cp932'))
                except:
                    break
                j += 2
            t = ''.join(ch)
            if t:
                segs.append((bytes(cur_gap), t))
                cur_gap = bytearray()
                i = j
                continue
        cur_gap.append(c)
        i += 1
    if cur_gap:
        segs.append((bytes(cur_gap), ''))
    return segs
for kk in (12,):
    print('=== entry %d ===' % kk)
    for g, t in align(kk):
        if t:
            print('  %-40s %s' % ('[' + ' '.join(('%02x' % b for b in g[:20])) + ('...' if len(g) > 20 else '') + ']', t))
        else:
            print('  %-40s (无文本)' % ('[' + ' '.join(('%02x' % b for b in g[:40])) + ']'))
