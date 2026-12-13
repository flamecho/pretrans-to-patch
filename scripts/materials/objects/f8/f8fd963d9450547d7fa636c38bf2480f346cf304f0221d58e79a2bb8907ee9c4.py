"""Per-code glyph recovery via context bigram scoring against atlas chars."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, collections
lm = pickle.load(open(_ptp_config.value('input_bc477a5582'), 'rb'))
bi, uni = (lm['bi'], lm['uni'])
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
cands = list(_ptp_config.value('text_data_ed8e7ed546'))
cands += list(_ptp_config.value('text_data_3a2ffa90a6'))
cands += list('、。！？…「」『』（）【】・ー～／＼＋－＝≠＜＞＃＆＊＠％ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ０１２３４５６７８９')
cands += list('\u3000\u3000')
cands = list(dict.fromkeys(cands))
msgs = pickle.load(open(_ptp_config.value('input_90bceefbf7'), 'rb'))
toks_all = []
for mid, b in msgs:
    t = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                t.append(('k', b[m:m + 2].decode('cp932')))
            except:
                t.append(('k', '?'))
            m += 2
            continue
        t.append(('c', x))
        m += 1
    if t:
        toks_all.append(t)
from collections import Counter
cnt = Counter()
for t in toks_all:
    for typ, v in t:
        if typ == 'c':
            cnt[v] += 1
print('codes:', len(cnt))

def score_char(ch, ctx_before, ctx_after):
    s = 0.0
    n = 0
    for cb in ctx_before:
        c = (cb, ch)
        s += math.log(bi[c] / uni[cb]) if bi.get(c, 0) > 0 else -9
        n += 1
    for ca in ctx_after:
        c = (ch, ca)
        s += math.log(bi[c] / uni[ch]) if bi.get(c, 0) > 0 else -9
        n += 1
    return s / max(n, 1)
result = {}
for code in cnt:
    before = []
    after = []
    for t in toks_all:
        for i, (typ, v) in enumerate(t):
            if typ == 'c' and v == code:
                if i > 0 and t[i - 1][0] == 'k':
                    before.append(t[i - 1][1])
                if i > 1 and t[i - 1][0] == 'c' and (t[i - 2][0] == 'k'):
                    before.append(t[i - 2][1])
                if i < len(t) - 1 and t[i + 1][0] == 'k':
                    after.append(t[i + 1][1])
                if i < len(t) - 2 and t[i + 1][0] == 'c' and (t[i + 2][0] == 'k'):
                    after.append(t[i + 2][1])
    best = sorted(((score_char(c, before, after), c) for c in cands), reverse=True)[:5]
    result[code] = best
pickle.dump(result, open(_ptp_config.value('input_4a6a937c37'), 'wb'), -1)
for code in sorted(result, key=lambda c: -cnt[c])[:40]:
    print('0x%02x n=%d -> %s' % (code, cnt[code], ' '.join(('%s(%.2f)' % (c, s) for s, c in result[code]))))
