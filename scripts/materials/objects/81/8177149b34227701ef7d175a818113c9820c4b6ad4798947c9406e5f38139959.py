"""最终求解: 
 token = SJIS(含 R2) | 单字节码
 把"连续非 SJIS 段"视为一个 gap, 由 LM 求解其应填假名; 迭代。
 数据驱动: 同一 gap 的所有出现必须给出相同填充才采纳。
"""
import struct, collections, json, math, sys, os

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o == 8230) or (o == 12288)

def tokenize(blob, C, sz):
    """-> list of (kind, val): kind 1=sjis char, 0=code byte ; 0xFF='\x00'段界"""
    d = blob[C:C + sz]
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

def build(blob, ents):
    seqs = []
    for k, C, sz in ents:
        seqs.append(tokenize(blob, C, sz))
    return seqs

def collect_gaps(seqs):
    occ = collections.defaultdict(list)
    for seq in seqs:
        i = 0
        while i < len(seq):
            if seq[i][0] == 0:
                j = i
                g = []
                while j < len(seq) and seq[j][0] == 0:
                    g.append(seq[j][1])
                    j += 1
                L = []
                p = i - 1
                while p >= 0 and seq[p][0] == 1 and (len(L) < 8):
                    L.append(seq[p][1])
                    p -= 1
                R = []
                p = j
                while p < len(seq) and seq[p][0] == 1 and (len(R) < 8):
                    R.append(seq[p][1])
                    p += 1
                occ[bytes(g)].append((''.join(reversed(L)), ''.join(R)))
                i = j
            else:
                i += 1
    return occ
if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else 'out1/event.enc'
    blob, ents = load(src)
    seqs = build(blob, ents)
    occ = collect_gaps(seqs)
    print('entries=%d  不同 gap=%d  总 gap 出现=%d' % (len(ents), len(occ), sum((len(v) for v in occ.values()))))
    json.dump({'n_entries': len(ents), 'n_gaps': len(occ)}, open('gaps_stats.json', 'w'))
    json.dump({k.hex(): v for k, v in occ.items()}, open('gaps_occ.json', 'w'), ensure_ascii=False)
