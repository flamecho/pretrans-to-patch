raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
SKIP = set([0, 7, 10, 255])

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
        toks.append(('1b', x, mp.get(x, '?')))
        m += 1
    return toks
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしょう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
bigS = ''.join(EXPECT)
bigB = b''.join((msgs[i][1] for i in range(2, 16)))
T = tokens(bigB)
S = bigS
N = len(T)
M = len(S)
INF = -10 ** 9
dp = [[0] * (M + 1) for _ in range(N + 1)]
bk = [[None] * (M + 1) for _ in range(N + 1)]
for i in range(1, N + 1):
    dp[i][0] = dp[i - 1][0] + (-1 if T[i - 1][0] == '1b' else -10)
    bk[i][0] = 'U'
for j in range(1, M + 1):
    dp[0][j] = dp[0][j - 1] - 1
    bk[0][j] = 'L'
for i in range(1, N + 1):
    for j in range(1, M + 1):
        best = INF
        bp = None
        ti = T[i - 1]
        if ti[0] == '2b':
            if ti[1] is not None and S[j - 1] == ti[1]:
                sc = dp[i - 1][j - 1] + 0
                if sc > best:
                    best = sc
                    bp = 'D'
        else:
            sc = dp[i - 1][j - 1] + 0
            if sc > best:
                best = sc
                bp = 'D'
        sc = dp[i - 1][j] + (-1 if ti[0] == '1b' else -10)
        if sc > best:
            best = sc
            bp = 'U'
        sc = dp[i][j - 1] - 1
        if sc > best:
            best = sc
            bp = 'L'
        dp[i][j] = best
        bk[i][j] = bp
pairs = []
i, j = (N, M)
while i > 0 and j > 0:
    bp = bk[i][j]
    if bp == 'D':
        ti = T[i - 1]
        if ti[0] == '1b':
            pairs.append((ti[1], S[j - 1]))
        i -= 1
        j -= 1
    elif bp == 'U':
        i -= 1
    else:
        j -= 1
pairs.reverse()
votes = collections.defaultdict(collections.Counter)
for code, ch in pairs:
    votes[code][ch] += 1
print('==== PER-CODE VOTE SUMMARY (from alignment) ====')
conflicts = []
for code in sorted(votes):
    c = votes[code]
    best = c.most_common()
    cur = mp.get(code, '<UNMAPPED>')
    tag = '' if len(best) == 1 else '  <-- CONFLICT'
    if len(best) > 1:
        conflicts.append(code)
    print('%02x : %s | current=%s%s' % (code, best, repr(cur), tag))
print('\nConflicted:', ['%02x' % c for c in conflicts])
newmap = dict(mp)
changed = []
for code in sorted(votes):
    c = votes[code]
    if len(c) == 1:
        ch = c.most_common(1)[0][0]
        if mp.get(code) != ch:
            changed.append((code, mp.get(code), ch))
        newmap[code] = ch
print('\nAUTO-CHANGED codes (%d):' % len(changed))
for code, old, new in changed:
    print('  %02x: %r -> %r' % (code, old, new))
pickle.dump({'mapping': newmap}, open('h1_mapH.pkl', 'wb'), -1)
print('\nSaved h1_mapH.pkl with', len(newmap), 'codes')
