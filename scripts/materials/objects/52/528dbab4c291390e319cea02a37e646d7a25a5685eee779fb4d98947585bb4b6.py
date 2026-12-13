raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
G = pickle.load(open('h1_mapG.pkl', 'rb'))['mapping']
SKIP = set([0, 7, 10, 255])
PUNCT = set('。、，？！…―〜・「」『』（）【】〈〉“”‘’・\u3000 .,!?()[]<>')

def is_punct(c):
    return c in PUNCT

def tokens(b):
    toks = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if x in SKIP:
            m += 1
            continue
        if 129 <= x <= 159 or 224 <= x <= 239:
            two = b[m:m + 2]
            try:
                ch = two.decode('cp932')
            except Exception:
                ch = None
            toks.append(('2b', ch))
            m += 2
            continue
        toks.append(('1b', x))
        m += 1
    return toks
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしろう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
MSG_LINES = {2: [0], 3: [1], 4: [2], 5: [3], 6: [4], 7: [5, 6], 8: [7], 9: [8], 10: [9], 11: [10], 12: [11], 13: [12], 14: [13], 15: [14]}

def align(T, S):
    N = len(T)
    M = len(S)
    NEG = -10 ** 9
    dp = [[0] * (M + 1) for _ in range(N + 1)]
    bk = [[0] * (M + 1) for _ in range(N + 1)]
    for i in range(1, N + 1):
        pen = -5 if T[i - 1][0] == '2b' else -2
        dp[i][0] = dp[i - 1][0] + pen
        bk[i][0] = 2
    for j in range(1, M + 1):
        dp[0][j] = dp[0][j - 1] + (0 if is_punct(S[j - 1]) else -1)
        bk[0][j] = 1
    for i in range(1, N + 1):
        for j in range(1, M + 1):
            best = NEG
            bp = 0
            ti = T[i - 1]
            if ti[0] == '2b':
                if ti[1] is not None and S[j - 1] == ti[1]:
                    s = dp[i - 1][j - 1]
                    if s > best:
                        best = s
                        bp = 0
            else:
                ch = S[j - 1]
                s = dp[i - 1][j - 1] + (1 if is_punct(ch) else 0)
                if s > best:
                    best = s
                    bp = 0
            s = dp[i - 1][j] + (-5 if ti[0] == '2b' else -2)
            if s > best:
                best = s
                bp = 2
            s = dp[i][j - 1] + (0 if is_punct(S[j - 1]) else -1)
            if s > best:
                best = s
                bp = 1
            dp[i][j] = best
            bk[i][j] = bp
    pairs = []
    i, j = (N, M)
    while i > 0 and j > 0:
        bp = bk[i][j]
        if bp == 0:
            ti = T[i - 1]
            if ti[0] == '1b' and (not is_punct(S[j - 1])):
                pairs.append((ti[1], S[j - 1]))
            i -= 1
            j -= 1
        elif bp == 2:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return pairs
allp = collections.defaultdict(collections.Counter)
for idx in range(2, 16):
    mid, raw = msgs[idx]
    T = tokens(raw)
    S = ''.join((EXPECT[k] for k in MSG_LINES[idx]))
    for code, ch in align(T, S):
        allp[code][ch] += 1
newmap = dict(G)
changed = []
conflicts = []
for code in sorted(allp):
    c = allp[code].most_common()
    if len(c) == 1:
        ch = c[0][0]
        if G.get(code) != ch:
            changed.append((code, G.get(code), ch))
        newmap[code] = ch
    else:
        conflicts.append(code)
print('CONFLICTS:', ['%02x:%s' % (x, allp[x].most_common()) for x in conflicts])
print('\nCHANGED (%d):' % len(changed))
for code, o, n in changed:
    print('  %02x: %r -> %r' % (code, o, n))
pickle.dump({'mapping': newmap}, open('h1_mapH.pkl', 'wb'), -1)
print('\nSaved h1_mapH.pkl')
