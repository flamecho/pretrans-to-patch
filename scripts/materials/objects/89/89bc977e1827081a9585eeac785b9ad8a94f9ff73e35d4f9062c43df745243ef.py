raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']

def is_kanji(c):
    return '一' <= c <= '鿿' or '㐀' <= c <= '䶿'

def parse_bytes(b):
    """Return list of atoms: ('k', char) for 2-byte kanji, ('c', code) for 1-byte code."""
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

def align(S, atoms):
    """Greedy align expected string S to byte atoms, kanji as anchors.
    Returns list of (code, char) for 1-byte codes, and report anomalies."""
    pairs = []
    si = 0
    n = len(S)
    skipped_s = []
    extra_c = []
    for atom in atoms:
        if atom[0] == 'k':
            kch = atom[1]
            while si < n and (not is_kanji(S[si])):
                skipped_s.append(S[si])
                si += 1
            if si >= n or S[si] != kch:
                return (None, ('KANJI-MISMATCH', kch, S[si] if si < n else '<end>', skipped_s))
            si += 1
        else:
            code = atom[1]
            if si < n and (not is_kanji(S[si])):
                pairs.append((code, S[si]))
                si += 1
            else:
                extra_c.append(code)
    while si < n:
        skipped_s.append(S[si])
        si += 1
    return (pairs, (skipped_s, extra_c))
EXPECT = _ptp_config.value('expect_bbca7b634a')
votes = collections.defaultdict(collections.Counter)
for idx in range(7, 17):
    mid, b = msgs[idx]
    S = EXPECT[idx]
    atoms = parse_bytes(b)
    pairs, info = align(S, atoms)
    print('==== idx %d (id %d) ====' % (idx, mid))
    if pairs is None:
        print('  ANOMALY', info)
        pass
    else:
        for code, ch in pairs:
            votes[code][ch] += 1
        print('  pairs:', pairs)
    if isinstance(info, tuple) and len(info) == 2:
        sk, ec = info
        if sk:
            print('  skipped-S (extra punct):', sk)
        if ec:
            print('  extra-codes (no char):', ['%02x' % c for c in ec])
print('\n==== PER-CODE VOTE SUMMARY ====')
for code in sorted(votes):
    c = votes[code]
    best = c.most_common()
    cur = mp.get(code, '<UNMAPPED>')
    flag = '' if len(best) == 1 else '  <-- CONFLICT'
    print('%02x : %s | current=%s%s' % (code, best, cur, flag))
