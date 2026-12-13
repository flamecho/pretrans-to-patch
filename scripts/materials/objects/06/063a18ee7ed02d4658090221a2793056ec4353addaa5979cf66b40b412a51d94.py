"""检验单字节码假说: 对候选映射的每个字节, 扫全库取其上下文, LM 投票看是否一致。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, math

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((C, sz))

def tokenize(d):
    i = 0
    seq = []
    while i < len(d):
        c = d[i]
        if c == 0:
            seq.append((2, None))
            i += 1
            continue
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            t = d[i + 1]
            if c == 130 and 64 <= t <= 145:
                try:
                    seq.append((1, bytes([130, t + 96]).decode('cp932')))
                    i += 2
                    continue
                except:
                    pass
            try:
                seq.append((1, d[i:i + 2].decode('cp932')))
                i += 2
                continue
            except:
                pass
        seq.append((0, c))
        i += 1
    return seq
seqs = [tokenize(blob[C:C + sz]) for C, sz in ents]
ctx = collections.defaultdict(list)
for seq in seqs:
    for j, (k, v) in enumerate(seq):
        if k != 0:
            continue
        L = []
        p = j - 1
        while p >= 0 and seq[p][0] == 1 and (len(L) < 4):
            L.append(seq[p][1])
            p -= 1
        R = []
        p = j + 1
        while p < len(seq) and seq[p][0] == 1 and (len(R) < 4):
            R.append(seq[p][1])
            p += 1
        ctx[v].append((''.join(reversed(L)), ''.join(R)))
L = json.load(open('lm2.json'))
bi = dict(L['bi'])
tri = dict(L['tri'])
CAND = [chr(c) for c in range(12353, 12439)] + list('、。「」？！ー…をはがにでとし')
CAND = list(dict.fromkeys(CAND))

def vote(samps):
    sc = collections.Counter()
    for l, r in samps:
        if not l or not r:
            continue
        for ch in CAND:
            v = math.log(bi.get(l[-1] + ch, 0) + 1e-09) + math.log(bi.get(ch + r[0], 0) + 1e-09)
            if len(l) >= 2:
                v += math.log(tri.get(l[-2:] + ch, 0) + 1e-09) * 1.5
            if len(r) >= 2:
                v += math.log(tri.get(ch + r[0] + r[1], 0) + 1e-09) * 1.5
            sc[ch] += v
    return sc.most_common(3)
print('检验候选单字节码:')
test = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が', 92: 'し', 9: 'く', 93: 'い', 13: 'ま', 220: 'す', 200: 'な', 100: 'さ', 4: 'ん'}
for b, expect in test.items():
    s = ctx.get(b, [])
    if len(s) < 5:
        print('  %02x (期望%s): 样本 %d 太少' % (b, expect, len(s)))
        continue
    top = vote(s[:4000])
    print('  %02x (期望 %s) n=%-6d top3: %s' % (b, expect, len(s), ' '.join(('%s:%.1f' % (a, v / len(s[:4000])) for a, v in top))))
