"""结构分析: 判断每个单字节码是"控制码"还是"字符码"。
关键判据:
 A) 控制码通常成对/成组出现, 且后继字节分布有规律(op + payload)
 B) 字符码的左右邻接应是"自然日语搭配", 可用明文 bigram 检验
 C) 若某码的高频后继集中在一个小集合 → 它是指令头(op)
 D) 若某码自身频率极高但作为"字符"会导致 EM 退化 → 控制码
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, json, collections, math, sys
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
                seq.append((1, d[i:i + 2].decode('cp932')))
                i += 2
                continue
            except:
                pass
        seq.append((0, c))
        i += 1
    seqs.append(seq)
freq = collections.Counter()
succ = collections.defaultdict(collections.Counter)
pred = collections.defaultdict(collections.Counter)
for seq in seqs:
    for j, (k, v) in enumerate(seq):
        if k != 0:
            continue
        freq[v] += 1
        for p in range(j + 1, len(seq)):
            if seq[p][0] == 0:
                succ[v][seq[p][1]] += 1
                break
            else:
                break
        for p in range(j - 1, -1, -1):
            if seq[p][0] == 0:
                pred[v][seq[p][1]] += 1
                break
            else:
                break
tot = sum(freq.values())
print('total code tokens:', tot, 'distinct:', len(freq))
print()
print('%-5s %-8s %-7s %-7s %s' % ('code', 'freq', '%', 'suc1c', 'top successors (code bytes)'))
for code, c in freq.most_common(60):
    s = succ[code]
    st = sum(s.values())
    top = s.most_common(4)
    ratio = top[0][1] / st if st else 0
    print('%-5d %-8d %-6.2f%% %-7.2f %s' % (code, c, 100 * c / tot, ratio, ' '.join(('%d:%.0f%%' % (k, 100 * v / st) for k, v in top)) if st else '-'))
print()
print('=== ?c 家族 (低 nibble = c) ===')
fam = [c for c in freq if c & 15 == 12]
for code in sorted(fam):
    s = succ[code]
    st = sum(s.values())
    sc = sum((v for k, v in s.items() if k & 15 == 12))
    print('  %3d: freq=%-6d succ=?c ratio=%.2f  top=%s' % (code, freq[code], sc / st if st else 0, ' '.join(('%d:%.0f%%' % (k, 100 * v / st) for k, v in s.most_common(3))) if st else '-'))
json.dump({'freq': dict(freq), 'succ': {str(k): {str(a): b for a, b in v.items()} for k, v in succ.items()}, 'pred': {str(k): {str(a): b for a, b in v.items()} for k, v in pred.items()}}, open('structure.json', 'w'))
print()
print('saved structure.json')
