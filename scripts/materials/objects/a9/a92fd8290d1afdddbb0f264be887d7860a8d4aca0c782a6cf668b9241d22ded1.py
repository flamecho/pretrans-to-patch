raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
SKIP = set([0, 7, 10, 255])

def decode_to(b):
    D = []
    raw = []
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
                ch = '�'
            D.append(ch)
            raw.append(None)
            m += 2
            continue
        D.append(mp.get(x, '[%02x]' % x))
        raw.append(x)
        m += 1
    return (D, raw)
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしょう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
bigS = ''.join(EXPECT)
D, raw = decode_to(b''.join((msgs[i][1] for i in range(2, 16))))
Nd, Ns = (len(D), len(bigS))
INF = -10 ** 9
dp = [[0] * (Ns + 1) for _ in range(Nd + 1)]
bk = [[0] * (Ns + 1) for _ in range(Nd + 1)]
for i in range(1, Nd + 1):
    dp[i][0] = -i
    bk[i][0] = 2
for j in range(1, Ns + 1):
    dp[0][j] = -j
    bk[0][j] = 1
for i in range(1, Nd + 1):
    for j in range(1, Ns + 1):
        best = dp[i - 1][j - 1] + (1 if D[i - 1] == bigS[j - 1] else 0)
        bp = 0
        sc = dp[i - 1][j] - 1
        if sc > best:
            best = sc
            bp = 2
        sc = dp[i][j - 1] - 1
        if sc > best:
            best = sc
            bp = 1
        dp[i][j] = best
        bk[i][j] = bp
pairs = []
i, j = (Nd, Ns)
while i > 0 and j > 0:
    bp = bk[i][j]
    if bp == 0:
        d = D[i - 1]
        s = bigS[j - 1]
        if d != s and raw[i - 1] is not None:
            pairs.append((raw[i - 1], s))
        i -= 1
        j -= 1
    elif bp == 2:
        i -= 1
    else:
        j -= 1
pairs.reverse()
votes = collections.defaultdict(collections.Counter)
for code, ch in pairs:
    votes[code][ch] += 1
print('==== PER-CODE VOTE SUMMARY ====')
conflicts = []
for code in sorted(votes):
    c = votes[code].most_common()
    cur = mp.get(code, '<UNM>')
    if len(c) > 1:
        conflicts.append(code)
    print('%02x : %s | cur=%r%s' % (code, c, cur, '  <C>' if len(c) > 1 else ''))
print('\nConflicts:', ['%02x' % c for c in conflicts])
newmap = dict(mp)
changed = []
for code in sorted(votes):
    c = votes[code]
    if len(c) == 1:
        ch = c.most_common(1)[0][0]
        if mp.get(code) != ch:
            changed.append((code, mp.get(code), ch))
        newmap[code] = ch
print('\nCHANGED (%d):' % len(changed))
for code, o, n in changed:
    print('  %02x: %r -> %r' % (code, o, n))
pickle.dump({'mapping': newmap}, open('h1_mapH.pkl', 'wb'), -1)
print('Saved h1_mapH.pkl')
