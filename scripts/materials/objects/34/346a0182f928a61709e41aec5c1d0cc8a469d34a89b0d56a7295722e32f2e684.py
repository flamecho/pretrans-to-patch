"""Calibrate h1 code table using known opening lines, against full MESSAGES.
Kanji = 2-byte SJIS cleartext anchors; hiragana/punctuation = single-byte codes to learn.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
msgs = pickle.load(open(_ptp_config.value('input_88aa2d0f3a'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_6b7d783927'), 'rb'))['mapping']
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしょう？制服、とっても似合ってるよ。']

def is_kanji(c):
    return '一' <= c <= '鿿' or '㐀' <= c <= '䶿'

def align(S, B):
    pos = 0
    pairs = []
    for c in S:
        if is_kanji(c):
            enc = c.encode('cp932')
            if B[pos:pos + 2] != enc:
                return None
            pos += 2
        else:
            if pos >= len(B):
                return None
            pairs.append((B[pos], c))
            pos += 1
    if pos != len(B):
        return None
    return pairs

def decode_known(B):
    o = []
    m = 0
    while m < len(B):
        x = B[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(B):
                try:
                    o.append(B[m:m + 2].decode('cp932'))
                except:
                    o.append('??')
                m += 2
                continue
        o.append(mp.get(x, '[%02x]' % x))
        m += 1
    return ''.join(o)
allpairs = collections.defaultdict(list)
for li, S in enumerate(EXPECT):
    cands = []
    for idx, (mid, B) in enumerate(msgs):
        p = align(S, B)
        if p is not None:
            cands.append((idx, mid, p))
    print('==== LINE %d: %s' % (li, S))
    print('  candidates:', [(c[0], c[1]) for c in cands])
    for idx, mid, p in cands:
        print('  msg[%d] id=%d  decoded=[%s]' % (idx, mid, decode_known(msgs[idx][1])))
        print('    NEW pairs:', p)
        for code, ch in p:
            allpairs[code].append(ch)
print('\n==== AGGREGATED code -> char (from known lines) ====')
for code in sorted(allpairs):
    chars = allpairs[code]
    uniq = list(dict.fromkeys(chars))
    old = mp.get(code, '<none>')
    flag = '' if old in uniq or old == '<none>' else '  <<< CONFLICT old=%r' % old
    print('  code %02x (%d): %s   old=%r%s' % (code, code, uniq, old, flag))
