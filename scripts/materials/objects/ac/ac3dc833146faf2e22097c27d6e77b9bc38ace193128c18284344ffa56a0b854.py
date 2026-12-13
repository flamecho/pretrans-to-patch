"""最终提取 v3 (高效): gap 用 bigram/trigram 打分填 0-2 假名, 结果缓存。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, json, math, sys

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
L = json.load(open('lm3.json'))
UNI = dict(L['uni'])
BI = dict(L['bi'])
TRI = dict(L['tri'])
CAND = [c for c, _ in sorted(UNI.items(), key=lambda x: -x[1])[:150]]
CAND = [c for c in CAND if 12353 <= ord(c) <= 12439 or c in '、。「」？！ー…をはがにでとしゃゅょっ']
CAND = list(dict.fromkeys(CAND))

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

def segments(seq):
    segs = []
    cur = []
    for k, v in seq:
        if k == 2:
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append((k, v))
    if cur:
        segs.append(cur)
    return segs
_cache = {}

def best_fill(lb, rb, maxn=2):
    key = (lb[-2:], rb[:2], maxn)
    if key in _cache:
        return _cache[key]
    best = ('', -1e+18)
    for n in (1, 2):
        for a in CAND:
            if n == 1:
                ss = (a,)
            else:
                ss = []
            for a1 in CAND:
                if n == 1:
                    break
                ss.append(a1)
            if n == 1:
                combos = [(a,)]
            else:
                combos = [(a, b) for b in CAND]
            for combo in combos:
                s = ''.join(combo)
                txt = lb + s + rb
                v = 0.0
                base = len(lb)
                for i in range(max(1, base - 1), min(len(txt), base + len(s) + 1)):
                    bg = BI.get(txt[i - 1] + txt[i], 0)
                    v += math.log(bg + 1e-09)
                    if i >= 2:
                        v += math.log(TRI.get(txt[i - 2:i + 1], 0) + 1e-09) * 1.2
                v = v / max(1, n)
                if v > best[1]:
                    best = (s, v)
    _cache[key] = best[0]
    return best[0]

def render(seq):
    out = []
    for seg in segments(seq):
        parts = []
        i = 0
        while i < len(seg):
            k, v = seg[i]
            if k == 1:
                parts.append(v)
                i += 1
                continue
            j = i
            gap = []
            while j < len(seg) and seg[j][0] == 0:
                gap.append(seg[j][1])
                j += 1
            L_ = []
            p = i - 1
            while p >= 0 and seg[p][0] == 1 and (len(L_) < 6):
                L_.append(seg[p][1])
                p -= 1
            R_ = []
            p = j
            while p < len(seg) and seg[p][0] == 1 and (len(R_) < 6):
                R_.append(seg[p][1])
                p += 1
            parts.append(best_fill(''.join(reversed(L_)), ''.join(R_)))
            i = j
        t = ''.join(parts).strip()
        if t:
            out.append(t)
    return out

def load(path):
    blob = open(path, 'rb').read()
    n = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if C and 40 <= sz <= len(blob):
            ents.append((k, C, sz))
    return (blob, ents)

def go(src, outp, label, show=0):
    blob, ents = load(src)
    lines = []
    for k, C, sz in ents:
        lines += render(tokenize(blob[C:C + sz]))
    with open(outp, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('%-24s -> %6d 行 / %7d 字' % (label, len(lines), sum(map(len, lines))))
    for x in lines[:show]:
        print('   ', x)
    return lines
if __name__ == '__main__':
    L1 = go('out1/event.enc', _ptp_config.value('input_6b426d5751'), '裏語 薄桜鬼', 60)
