raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
G = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']
SKIP = set([0, 7, 10, 255])
PUNCT = set('。、，？！…―〜・「」『』（）【】〈〉“”‘’・\u3000 .,!?()[]<>')

def strip_punct(s):
    return ''.join((c for c in s if c not in PUNCT))
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしろう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
MSG_LINES = {2: [0], 3: [1], 4: [2], 5: [3], 6: [4], 7: [5, 6], 8: [7], 9: [8], 10: [9], 11: [10], 12: [11], 13: [12], 14: [13], 15: [14]}

def align_msg(raw, expected):
    pairs = {}
    si = 0
    m = 0
    n = len(raw)
    N = len(expected)
    while m < n and si < N:
        x = raw[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            two = raw[m:m + 2]
            try:
                ch = two.decode('cp932')
            except Exception:
                ch = None
            if ch is not None and si < N and (expected[si] == ch):
                si += 1
            else:
                return (None, '2b mismatch at si=%d exp=%s got=%s' % (si, expected[si] if si < N else '<>', ch))
            m += 2
            continue
        else:
            if x in SKIP:
                m += 1
                continue
            if si >= N:
                return (None, 'ran out of expected at code %02x' % x)
            pairs[x] = expected[si]
            si += 1
            m += 1
    if si != N:
        return (None, 'expected not fully consumed si=%d N=%d' % (si, N))
    return (pairs, None)
allpairs = collections.defaultdict(collections.Counter)
for idx in range(2, 16):
    mid, raw = msgs[idx]
    exp = strip_punct(''.join((EXPECT[k] for k in MSG_LINES[idx])))
    p, err = align_msg(raw, exp)
    if p is None:
        print('idx%d ALIGN FAIL: %s' % (idx, err))
        continue
    print('idx%d ok (%d codes)  exp_len=%d' % (idx, len(p), len(exp)))
    for code, ch in p.items():
        allpairs[code][ch] += 1
newmap = dict(G)
changed = []
conflicts = []
for code in sorted(allpairs):
    c = allpairs[code].most_common()
    if len(c) == 1:
        ch = c[0][0]
        if G.get(code) != ch:
            changed.append((code, G.get(code), ch))
        newmap[code] = ch
    else:
        conflicts.append(code)
print('\nCONFLICTS:', ['%02x:%s' % (c, allpairs[c].most_common()) for c in conflicts])
print('\nCHANGED (%d):' % len(changed))
for code, o, n in changed:
    print('  %02x: %r -> %r' % (code, o, n))
pickle.dump({'mapping': newmap}, open('h1_mapH.pkl', 'wb'), -1)
print('Saved h1_mapH.pkl')
