"""用文本段作锚点推断 VM 指令: 统计"文本段前一个字节"(应为 push/print 指令),
以及文本段结束后的字节序列(终结符)。"""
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

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o == 8230) or (o == 12288)

def runs(d):
    res = []
    i = 0
    while i < len(d) - 1:
        if islead(d[i]) and istrail(d[i + 1]):
            j = i
            ch = []
            while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]):
                try:
                    ch.append(d[j:j + 2].decode('cp932'))
                except:
                    break
                j += 2
            t = ''.join(ch)
            if len(t) >= 2 and sum((1 for x in t if isjp(x))) / len(t) >= 0.6:
                res.append((i, j, t))
            i = max(j, i + 1)
        else:
            i += 1
    return res
pre = collections.Counter()
pre2 = collections.Counter()
post = collections.Counter()
post2 = collections.Counter()
nseg = 0
for kk, C, sz in ents:
    d = blob[C:C + sz]
    for s, e, t in runs(d):
        nseg += 1
        if s >= 1:
            pre[d[s - 1]] += 1
        if s >= 2:
            pre2[d[s - 2], d[s - 1]] += 1
        if e < len(d):
            post[d[e]] += 1
        if e + 1 < len(d):
            post2[d[e], d[e + 1]] += 1
print('文本段数:', nseg)
print()
print('段前 1 字节 top20:', [(hex(k), v) for k, v in pre.most_common(20)])
print()
print('段前 2 字节 top20:', [('%02x %02x' % k, v) for k, v in pre2.most_common(20)])
print()
print('段后 1 字节 top20:', [(hex(k), v) for k, v in post.most_common(20)])
print()
print('段后 2 字节 top20:', [('%02x %02x' % k, v) for k, v in post2.most_common(20)])
