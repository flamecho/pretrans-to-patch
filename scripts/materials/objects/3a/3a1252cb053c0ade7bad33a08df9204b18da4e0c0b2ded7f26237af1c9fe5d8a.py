"""验证候选映射 c5=ま 0f=せ 41=ん 94=、 10=あ 06=り aa=が
方法: 找所有 "10 06 aa" 三元组(应=ありが), 看其后是否跟 SJIS "とう"/"と" 等。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))

def find(pat, ctx=16, limit=12):
    hits = []
    for kk, C, sz in ents:
        d = blob[C:C + sz]
        j = 0
        while True:
            f = d.find(pat, j)
            if f < 0:
                break
            hits.append((kk, f, d))
            j = f + 1
            if len(hits) >= limit:
                break
        if len(hits) >= limit:
            break
    return hits
for name, pat in [('10 06 aa (ありが?)', bytes([16, 6, 170])), ('c5 0f 41 (ません?)', bytes([197, 15, 65])), ('10 06 aa 82 c6 82 a4 (ありがとう<-SJIS?)', bytes([16, 6, 170, 130, 198, 130, 164]))]:
    hits = find(pat)
    print('=== %s : %d hits ===' % (name, len(hits)))
    for kk, f, d in hits[:6]:
        lo = max(0, f - 4)
        hi = min(len(d), f + len(pat) + 14)
        raw = d[lo:hi]
        print('  e%-3d @%-6d %s | %s' % (kk, f, ' '.join(('%02x' % b for b in raw)), raw.decode('cp932', 'replace')))
    print()
