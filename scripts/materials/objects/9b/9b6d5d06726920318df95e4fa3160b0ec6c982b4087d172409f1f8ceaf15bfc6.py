"""填空法: 每个 1 字节码 b, 收集 (左文, 右文) 上下文, 在明文语料里找最可能的单字。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json, collections, re, sys
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
seqs = []
for off, sz in ents:
    d = blob[off:off + sz]
    i = 0
    seq = []
    while i < len(d):
        c = d[i]
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
                seq.append((1, ch))
                i += 2
                continue
            except:
                pass
        seq.append((0, c))
        i += 1
    seqs.append(seq)
ctx = collections.defaultdict(list)
for seq in seqs:
    for j, (k, v) in enumerate(seq):
        if k != 0:
            continue
        L = []
        p = j - 1
        while p >= 0 and len(L) < 5:
            if seq[p][0] == 1:
                L.append(seq[p][1])
                p -= 1
            else:
                break
        R = []
        p = j + 1
        while p < len(seq) and len(R) < 5:
            if seq[p][0] == 1:
                R.append(seq[p][1])
                p += 1
            else:
                break
        L = ''.join(reversed(L))
        R = ''.join(R)
        ctx[v].append((L, R))
json.dump({k: v for k, v in ctx.items()}, open('ctx.json', 'w'), ensure_ascii=False)
print('codes with ctx:', len(ctx))
for c in (200, 197, 170, 15, 65, 148, 16, 6):
    print('=== %#04x (%d samples) ===' % (c, len(ctx[c])))
    for L, R in ctx[c][:12]:
        print('   %s[_]%s' % (L[-5:], R[:5]))
