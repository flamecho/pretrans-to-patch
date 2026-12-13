"""1字节码表求解器:
策略: gap 块 = 若干 1 字节字符码 (每字节 1 字). 控制字节需排除.
用 [前文明文]+[gap]+[后文明文] 样本, 以日语 bigram 打分, EM 迭代求码表."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, math, sys, json
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
KO = {2, 6, 9, 10, 14}

def de(d):
    out = []
    i = 0
    n = len(d)
    while i < n:
        c = d[i]
        if i + 1 < n and LEAD(c):
            t = d[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i, i + 2))
                        i += 2
                        continue
                    except:
                        pass
                try:
                    out.append((1, d[i:i + 2].decode('cp932'), i, i + 2))
                    i += 2
                    continue
                except:
                    pass
        if c in KO and i + 1 < n and (161 <= d[i + 1] <= 223):
            try:
                out.append((1, bytes([130, d[i + 1]]).decode('cp932'), i, i + 2))
                i += 2
                continue
            except:
                pass
        out.append((0, None, i, i + 1))
        i += 1
    return out

def load(path):
    blob = open(path, 'rb').read()
    cnt = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(cnt):
        off = 16 + k * 12
        if off + 12 > len(blob):
            break
        sz, s2, o = struct.unpack('<III', blob[off:off + 12])
        sz &= 2147483647
        if sz >= 40:
            ents.append((o, sz))
    return (blob, ents)
KANA = _ptp_config.value('text_data_987e87c4f9')
PUNCT = '、。「」『』？！…―ー・'
COMMON = _ptp_config.value('common_77db5532e3')
BIG = set(COMMON)

def bigram_score(s):
    if not s:
        return 0
    sc = 0
    for i in range(len(s) - 1):
        bg = s[i:i + 2]
        if bg in BIG:
            sc += 2
        elif s[i] in PUNCT or s[i + 1] in PUNCT:
            sc += 0.3
        else:
            sc -= 0.2
    for ch in s:
        if ch in KANA:
            sc += 0.1
        elif ch in PUNCT:
            sc += 0.05
    return sc
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}

def main(blob_path):
    blob, ents = load(blob_path)
    samples = []
    for o, sz in ents:
        d = blob[o:o + sz]
        toks = de(d)
        i = 0
        while i < len(toks):
            if toks[i][0] == 0:
                j = i
                while j < len(toks) and toks[j][0] == 0:
                    j += 1
                if i > 0 and j < len(toks) and (toks[i - 1][0] == 1) and (toks[j][0] == 1):
                    pre = ''.join((t[1] for t in toks[max(0, i - 4):i] if t[0] == 1))
                    post = ''.join((t[1] for t in toks[j:j + 4] if t[0] == 1))
                    samples.append((pre, d[toks[i][2]:toks[j - 1][3]], post))
                i = j
            else:
                i += 1
    print('samples', len(samples))
    short = [s for s in samples if len(s[1]) <= 6]
    print('short', len(short))
    posdist = collections.defaultdict(collections.Counter)
    for pre, g, post in short:
        for k, b in enumerate(g):
            posdist[b][k] += 1
    print('bytes at pos0 top:', [(hex(b), v) for b, v in collections.Counter((b for pre, g, post in short for b in g[:1])).most_common(25)])
    json.dump([[p, g.hex(), q] for p, g, q in short[:5000]], open('samples.json', 'w'), ensure_ascii=False)
    print('saved samples.json')
main(sys.argv[1])
