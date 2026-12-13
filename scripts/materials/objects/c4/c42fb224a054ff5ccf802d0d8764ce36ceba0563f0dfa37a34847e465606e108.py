raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
SKIP = set([0, 7, 10, 255])

def parse_bytes(b):
    items = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < n:
                two = b[m:m + 2]
                try:
                    ch = two.decode('cp932')
                    items.append(('2b', ch))
                    m += 2
                    continue
                except Exception:
                    pass
        items.append(('1b', x))
        m += 1
    return items
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしょう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
bigS = ''.join(EXPECT)
bigB = b''.join((msgs[i][1] for i in range(2, 16)))
items = parse_bytes(bigB)
votes = collections.defaultdict(collections.Counter)
segments = []
current_codes = []
cursor = 0
N = len(bigS)
missing = []
for it in items:
    if it[0] == '2b':
        C = it[1]
        j = cursor
        while j < N and bigS[j] != C:
            j += 1
        if j >= N:
            missing.append(C)
            break
        s_seg = bigS[cursor:j]
        segments.append((s_seg, list(current_codes)))
        current_codes = []
        cursor = j + 1
    else:
        code = it[1]
        if code in SKIP:
            continue
        current_codes.append(code)
segments.append((bigS[cursor:], list(current_codes)))
if missing:
    print('UNALIGNED 2b anchors (not found in S):', missing)
mismatch_count = 0
for si, (s_seg, b_codes) in enumerate(segments):
    k = len(b_codes)
    m = len(s_seg)
    n = min(k, m)
    for j in range(n):
        votes[b_codes[j]][s_seg[j]] += 1
    if k != m:
        mismatch_count += 1
        if mismatch_count <= 8:
            print('SEG %d Bcodes=%d Schars=%d' % (si, k, m))
            print('   B:', ' '.join(('%02x' % c for c in b_codes)))
            print('   S:', s_seg)
print('\n==== PER-CODE VOTE SUMMARY ====')
conflicts = []
for code in sorted(votes):
    c = votes[code]
    best = c.most_common()
    cur = mp.get(code, '<UNMAPPED>')
    if len(best) == 1:
        tag = ''
    else:
        tag = '  <-- CONFLICT'
        conflicts.append(code)
    print('%02x : %s | current=%s%s' % (code, best, repr(cur), tag))
print('\nConflicted codes:', ['%02x' % c for c in conflicts])
