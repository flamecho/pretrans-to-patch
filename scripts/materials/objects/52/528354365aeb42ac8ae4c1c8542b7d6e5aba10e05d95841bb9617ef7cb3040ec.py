"""把 entry 完整按 SJIS 解码(非文本字节用 · 标记), 看是否成句。"""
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

def show(kk, start=0, count=1200):
    C, sz = (ents[kk][1], ents[kk][2])
    d = blob[C:C + sz]
    out = []
    i = start
    while i < min(len(d), start + count):
        c = d[i]
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            try:
                out.append(d[i:i + 2].decode('cp932'))
                i += 2
                continue
            except:
                pass
        out.append('·')
        i += 1
    return ''.join(out)
for kk in (12,):
    print('=== entry %d (sz=%d) ===' % (kk, ents[kk][2]))
    t = show(kk)
    for i in range(0, len(t), 80):
        print('  %s' % t[i:i + 80])
    print()
