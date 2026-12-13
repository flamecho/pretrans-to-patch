raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, difflib, re
HERO = ['高塚梓', '高塚', '梓']
OTHERS = ['ダリウス', 'コハク', '秋兵', 'ルード', '政虎', '九段', '村雨', '千代', '清四郎', '有馬', '駒野', '神子', '龍神', 'カグツチ']

def diff_spans(a, b):
    sm = difflib.SequenceMatcher(None, a, b)
    sp_a = []
    sp_b = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            sp_a.append(a[i1:i2])
            sp_b.append(b[j1:j2])
    return (''.join(sp_a), ''.join(sp_b))
for tag, p in (('ORG', _ptp_config.value('input_a6ce5b9e1e')), ('PK', _ptp_config.value('input_f822973b08'))):
    lines = io.open(p, encoding='utf-8-sig').read().split('\n')
    cands = []
    for i in range(len(lines) - 1):
        a, b = (lines[i], lines[i + 1])
        if len(a) < 5 or len(b) < 5:
            continue
        r = difflib.SequenceMatcher(None, a, b).ratio()
        if r < 0.68 or a == b:
            continue
        sa, sb = diff_spans(a, b)
        a_has = any((h in sa for h in HERO))
        b_has = any((h in sb for h in HERO))
        oth = [o for o in OTHERS if o in sa or o in sb]
        if a_has != b_has:
            cands.append((i + 1, round(r, 2), a, b, sa, sb, oth))
    print(f'=== {tag}: 名字差异候选 {len(cands)} ===')
    for n, r, a, b, sa, sb, oth in cands:
        flag = 'DROP-B' if any((h in sa for h in HERO)) else 'DROP-A'
        note = '  ⚠其他名:' + ','.join(oth) if oth else ''
        print(f'{n} [{r}] {flag}{note}')
        print(f'   A: {a}')
        print(f'   B: {b}')
        print(f'   差A={sa!r} 差B={sb!r}')
    print()
