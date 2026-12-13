raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']

def is_kanji(c):
    return '一' <= c <= '鿿' or '㐀' <= c <= '䶿'
SKIP = set([0, 7, 10, 255])

def parse_bytes(b):
    atoms = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            two = b[m:m + 2]
            try:
                ch = two.decode('cp932')
            except Exception:
                ch = None
            atoms.append(('k', ch, two))
            m += 2
        else:
            atoms.append(('c', x, bytes([x])))
            m += 1
    return atoms

def segment(atoms):
    """Return (segs, kanji_list). segs = list of code-lists alternating with kanji.
    Structure: [codelist0, kanji0, codelist1, kanji1, ..., codelistN]."""
    segs = [[]]
    kanji = []
    for a in atoms:
        if a[0] == 'k':
            if a[1] is None:
                segs[-1].append(('?', a[2]))
            else:
                kanji.append(a[1])
                segs.append(a[1])
                segs.append([])
        else:
            code = a[1]
            if code in SKIP:
                continue
            segs[-1].append(('c', code))
    return (segs, kanji)

def segment_str(S):
    segs = [[]]
    kanji = []
    for ch in S:
        if is_kanji(ch):
            kanji.append(ch)
            segs.append(ch)
            segs.append([])
        else:
            segs[-1].append(('c', ch))
    return (segs, kanji)
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしょう？制服、とっても似合ってるよ。', '本当？', '息切らせて走ってくるから、何かと思えば…こいつにお世辞言ったってしょうがねぇだろ。', 'お世辞じゃないよ。高校の制服着てるせいかな、なんだか大人っぽく見えるもの。', 'でも、ちょっと淋しいな。同じ中学だったのに、ボクだけ置いてかれちゃったみたいで...', '詩紋くん、元気だして。置いていっちゃうなんてことしないよ。', 'ねぇ、今日、放課後一緒に寄り道しようか。待ち合わせして。', 'えっ？', '中学と高校、遠くないもの。これからも毎日だって一緒に遊べるよ。', 'うん、ありがとう。', 'どこに行こうかな。この間、新しくできたっていうカフェもいいし――。']
bigS = ''.join(EXPECT)
bigB = b''.join((msgs[i][1] for i in range(2, 16)))
Bsegs, KB = segment(parse_bytes(bigB))
Ssegs, KS = segment_str(bigS)
print('KB len', len(KB), 'KS len', len(KS))
if KB != KS:
    for i in range(min(len(KB), len(KS))):
        if KB[i] != KS[i]:
            print('  KANJI DIVERGE at', i, 'B=%s S=%s' % (KB[i], KS[i]))
            print('  B around:', KB[max(0, i - 3):i + 3])
            print('  S around:', KS[max(0, i - 3):i + 3])
            break
    else:
        print('  one list is longer; B extra:', KB[min(len(KB), len(KS)):], 'S extra:', KS[min(len(KB), len(KS)):])
else:
    print('  KANJI SEQUENCES MATCH')
votes = collections.defaultdict(collections.Counter)
mismatches = []
if KB == KS:
    for i in range(0, len(Bsegs), 2):
        bseg = Bsegs[i]
        sseg = Ssegs[i]
        n = min(len(bseg), len(sseg))
        for j in range(n):
            bc = bseg[j][1]
            sc = sseg[j][1]
            votes[bc][sc] += 1
        if len(bseg) != len(sseg):
            mismatches.append((i, len(bseg), len(sseg), ''.join((x[1] if isinstance(x[1], str) else '%02x' % x[1] for x in bseg)), ''.join((x[1] for x in sseg))))
    print('\nSEGMENT LENGTH MISMATCHES:')
    for mm in mismatches:
        print('  seg%d Bcodes=%d Schars=%d' % (mm[0], mm[1], mm[2]))
        print('     B:', mm[3])
        print('     S:', mm[4])
print('\n==== PER-CODE VOTE SUMMARY (new candidate pairs) ====')
for code in sorted(votes):
    c = votes[code]
    best = c.most_common()
    cur = mp.get(code, '<UNMAPPED>')
    flag = '' if len(best) == 1 else '  <-- CONFLICT'
    print('%02x : %s | current=%s%s' % (code, best, repr(cur), flag))
