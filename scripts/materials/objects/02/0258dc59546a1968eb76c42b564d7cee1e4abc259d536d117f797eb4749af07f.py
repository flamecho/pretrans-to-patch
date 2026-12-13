"""Calibrate h1 code table using known opening lines.
For each expected line, align against every main block: kanji are 2-byte SJIS
cleartext (fixed anchors); hiragana/punctuation are single-byte codes to learn.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
main = pickle.load(open(_ptp_config.value('input_34c6119778'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_395984473e'), 'rb'))['mapping']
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
for li, S in enumerate(EXPECT):
    hits = []
    for i, B in enumerate(main):
        p = align(S, B)
        if p is not None:
            hits.append((i, p))
    print('==== LINE %d: %s' % (li, S))
    print('  candidates:', [h[0] for h in hits])
    for i, p in hits:
        print('  block %d  decoded=[%s]' % (i, decode_known(main[i])))
        print('    pairs:', p)
