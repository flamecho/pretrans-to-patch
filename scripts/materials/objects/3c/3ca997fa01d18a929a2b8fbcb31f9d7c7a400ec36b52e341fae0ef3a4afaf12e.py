"""迭代式码表求解 R1: 用已确证码解码全库, 建 LM, 为未编码投票; 反复。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, math, collections, struct, sys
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
KNOWN = {200: 'な', 197: 'ま', 170: 'が', 15: 'せ', 148: '、', 16: 'あ', 6: 'り', 65: 'ん', 92: 'し', 9: 'く'}

def decode(seq, tbl):
    out = []
    for k, v in seq:
        if k == 1:
            out.append(v)
        else:
            out.append(tbl.get(v, '□'))
    return ''.join(out)

def buildlm(texts):
    uni = collections.Counter()
    bi = collections.Counter()
    tri = collections.Counter()
    for t in texts:
        t = t.replace('□', '')
        for i, ch in enumerate(t):
            uni[ch] += 1
            if i >= 1:
                bi[t[i - 1] + ch] += 1
            if i >= 2:
                tri[t[i - 2] + ch] += 1
    return (uni, bi, tri)
CAND = [chr(c) for c in range(12353, 12439)] + list('、。「」？！ー…をはがにでとし、')
CAND = list(dict.fromkeys(CAND))

def vote_all(seqs, tbl, uni, bi, tri, minn=6):
    ctx = collections.defaultdict(list)
    for seq in seqs:
        for j, (k, v) in enumerate(seq):
            if k != 0 or v in tbl:
                continue
            L = []
            p = j - 1
            while p >= 0 and len(L) < 4:
                if seq[p][0] == 1:
                    L.append(seq[p][1])
                    p -= 1
                else:
                    p -= 1 if seq[p][0] == 0 and seq[p][1] in tbl else 0
                    break
            R = []
            p = j + 1
            while p < len(seq) and len(R) < 4:
                if seq[p][0] == 1:
                    R.append(seq[p][1])
                    p += 1
                else:
                    p += 1 if seq[p][0] == 0 and seq[p][1] in tbl else 0
                    break
            L = ''.join(reversed(L))
            R = ''.join(R)
            ctx[v].append((L, R))
    new = {}
    for code, samps in ctx.items():
        good = [(l, r) for l, r in samps if l and r]
        if len(good) < minn:
            continue
        sc = collections.Counter()
        for l, r in good:
            for ch in CAND:
                v = math.log(bi.get(l[-1] + ch, 0) + 1e-09) + math.log(bi.get(ch + r[0], 0) + 1e-09)
                if len(l) >= 2:
                    v += math.log(tri.get(l[-2] + l[-1] + ch, 0) + 1e-09) * 1.6
                if len(r) >= 2:
                    v += math.log(tri.get(ch + r[0] + r[1], 0) + 1e-09) * 1.6
                v += math.log(uni.get(ch, 0) + 1e-09) * 0.25
                sc[ch] += v
        top = sc.most_common(2)
        new[code] = (top[0][0], top[0][1] - top[1][1], len(good))
    return new
tbl = dict(KNOWN)
for it in range(5):
    texts = [decode(s, tbl) for s in seqs]
    uni, bi, tri = buildlm(texts)
    cand = vote_all(seqs, tbl, uni, bi, tri)
    added = 0
    for code, (ch, gap, n) in sorted(cand.items(), key=lambda x: -x[1][2]):
        if gap > 3.0 and n >= 20:
            tbl[code] = ch
            added += 1
    print('iter %d: +%d codes -> total %d (LM: bi=%d tri=%d)' % (it, added, len(tbl), len(bi), len(tri)))
    if it == 4:
        print('--- 样例解码 (entry0 前 600 字) ---')
        t = decode(seqs[0], tbl)
        print(t[:600])
        unk = collections.Counter((v for s in seqs for k, v in s if k == 0 and v not in tbl))
        print('剩余未知 top:', unk.most_common(15))
json.dump({str(k): v for k, v in tbl.items()}, open('tbl_iter.json', 'w'), ensure_ascii=False)
