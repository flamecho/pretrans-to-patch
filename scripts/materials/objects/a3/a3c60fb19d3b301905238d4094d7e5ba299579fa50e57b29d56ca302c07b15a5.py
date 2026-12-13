"""Calibrate h1 code table using known opening lines (msg ids 0-4).
Kanji = 2-byte cp932 cleartext anchors; hiragana/punctuation = single-byte codes.
Lenient alignment: match as far as possible; allow the message to be a prefix of
the expected line (user's typed text may have minor differences)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
msgs = pickle.load(open(_ptp_config.value('input_6fbfa4f647'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_a69cdbf6b8'), 'rb'))['mapping']
by_id = {mid: b for mid, b in msgs}
EXPECT = ['うーん、いい天気。絶好の入学式日和だね。', 'お前は気楽でいいよな。式なんて面倒くさいだけだろ。', 'ねぇ、待って〜！', 'あっ、詩紋くん。おはよう。', 'よかった、追いついた。今日、入学式なんでしろう？制服、とっても似合ってるよ。']
IDX = [2, 3, 4, 5, 6]

def is_kanji(c):
    return '一' <= c <= '鿿' or '㐀' <= c <= '䶿'

def align_lenient(S, B):
    """Align expected S to bytes B. Returns list of (code, char) or None if no kanji matched.
    Tolerant of extra single-char punctuation the user added that is not in the game
    (when the game byte at that point is actually a kanji lead byte)."""
    pos = 0
    pairs = []
    si = 0
    kanji_matched = 0
    while si < len(S) and pos < len(B):
        c = S[si]
        if is_kanji(c):
            enc = c.encode('cp932')
            if pos + 2 <= len(B) and B[pos:pos + 2] == enc:
                pos += 2
                si += 1
                kanji_matched += 1
                continue
            else:
                if pos >= len(B):
                    break
                return None
        else:
            if 129 <= B[pos] <= 159 or 224 <= B[pos] <= 239:
                si += 1
                continue
            pairs.append((B[pos], c))
            pos += 1
            si += 1
    if kanji_matched == 0:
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
for li, (S, idx) in enumerate(zip(EXPECT, IDX)):
    if idx >= len(msgs):
        print('LINE %d: index %d out of range' % (li, idx))
        continue
    mid, B = msgs[idx]
    p = align_lenient(S, B)
    print('==== LINE %d (list idx %d, msg id %d) ====' % (li, idx, mid))
    print('  BEFORE:', decode_known(B))
    if p is None:
        print('  NO ALIGNMENT (kanji mismatch)')
        continue
    print('  pairs:', p)
    for code, ch in p:
        allpairs[code].append(ch)
print('\n==== AGGREGATED code -> char ====')
updates = {}
for code in sorted(allpairs):
    chars = list(dict.fromkeys(allpairs[code]))
    old = mp.get(code, '<none>')
    if len(chars) == 1:
        new = chars[0]
        if new != old:
            updates[code] = new
        print('  code %02x (%3d): -> %r   old=%r %s' % (code, code, new, old, '' if new == old else '  FIX'))
    else:
        print('  code %02x (%3d): AMBIGUOUS %r  old=%r' % (code, code, chars, old))
print('\nTotal fixes:', len(updates))
newmap = dict(mp)
for code, ch in updates.items():
    newmap[code] = ch
pickle.dump({'mapping': newmap, 'score': mp.get('score')}, open(_ptp_config.value('input_c1ee494abf'), 'wb'), -1)
print('saved h1_mapH.pkl')
print('\n==== RE-DECODE opening after fixes ====')
for li, (S, idx) in enumerate(zip(EXPECT, IDX)):
    if idx >= len(msgs):
        continue
    mid, B = msgs[idx]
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
        o.append(newmap.get(x, '[%02x]' % x))
        m += 1
    print('[%d] %s' % (li, ''.join(o)))
