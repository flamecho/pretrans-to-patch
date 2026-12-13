"""Test 'classic gojuon' order for codes 0x0e..0x59 (small kana & っ appended later)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
msgs = pickle.load(open(_ptp_config.value('input_384eec6731'), 'rb'))
BASE = 'あいうえおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもやゆよらりるれろわゐゑをん'
print('base len', len(BASE))

def build(tbl_str, start=14):
    m = {}
    for i, ch in enumerate(tbl_str):
        m[start + i] = ch
    return m

def toks(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                o.append(('k', b[m:m + 2].decode('cp932')))
            except Exception:
                o.append(('k', '?'))
            m += 2
            continue
        o.append(('c', x))
        m += 1
    return o
variants = {'A: base only (small kana unmapped)': BASE, 'B: base + small after ん': BASE + 'ぁぃぅぇぉゃゅょっ', 'C: with small inline (full JIS kana run)': _ptp_config.value('text_data_a558e68491')}
for name, tbl in variants.items():
    m = build(tbl)
    print('\n=== %s (len %d) ===' % (name, len(tbl)))
    shown = 0
    for mid, b in msgs:
        out = []
        for typ, v in toks(b):
            out.append(v if typ == 'k' else m.get(v, '[%02x]' % v))
        s = ''.join(out)
        if len(s) < 6:
            continue
        print(s)
        shown += 1
        if shown >= 10:
            break
