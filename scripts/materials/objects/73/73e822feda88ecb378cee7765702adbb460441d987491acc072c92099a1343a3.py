"""最终提取 v2:
 - token: SJIS(R1) / R2(82 40-91) / 00 段界 / 单字节码
 - 段内: SJIS 直接出; 码段用 FM(beam) 依 LM 填 0-3 假名
 - 迭代: 用已解出的全文本重建 LM, 再解一遍
输出: UTF-8 BOM + LF, 一段一行
"""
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
CAND = [c for c, _ in sorted(UNI.items(), key=lambda x: -x[1])[:120]]
CAND = [c for c in CAND if 12353 <= ord(c) <= 12439 or c in '、。「」？！ー…をはがにでとしゃゅょっ']
CAND = list(dict.fromkeys(CAND))
print('候选数', len(CAND))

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
    """按 00 切段, 每段 = token 列表"""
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

def fill_run(gap, lb, rb, tbl):
    key = bytes(gap).hex()
    if key in tbl:
        return tbl[key]
    best = ('', -1e+18)
    cands = ['']
    for n in range(1, 4):
        newc = []
        for pre in cands:
            for ch in CAND:
                s = pre + ch
                txt = lb + s + rb
                v = 0.0
                base = len(lb)
                for i in range(max(1, base - 1), min(len(txt), base + len(s) + 1)):
                    v += math.log(BI.get(txt[i - 1] + txt[i], 0) + 1e-09)
                v *= 1.0 / max(1, n)
                newc.append(s)
                if v > best[1]:
                    best = (s, v)
        cands = newc
    return best[0]

def render(seq, tbl):
    segs = segments(seq)
    out = []
    for seg in segs:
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
            lb = ''.join(reversed(L_))
            rb = ''.join(R_)
            f = fill_run(gap, lb, rb, tbl)
            parts.append(f)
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

def run(src, outp, label):
    blob, ents = load(src)
    tbl = {}
    for it in range(3):
        lines = []
        for k, C, sz in ents:
            lines += render(tokenize(blob[C:C + sz]), tbl)
        if it < 2:
            pass
    with open(outp, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('%-28s -> %6d 行 / %7d 字' % (label, len(lines), sum(map(len, lines))))
    return lines
if __name__ == '__main__':
    L1 = run('out1/event.enc', _ptp_config.value('input_cb6b2fd438'), '裏語 薄桜鬼')
    L2 = run('out2/event.enc', _ptp_config.value('input_030071aa7a'), '暁の調べ')
    print('--- game1 前 40 行 ---')
    for x in L1[:40]:
        print('  ', x)
