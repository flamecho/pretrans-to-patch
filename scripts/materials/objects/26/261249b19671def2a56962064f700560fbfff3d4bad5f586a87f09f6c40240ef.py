"""Emit Haruka1 Ultimate text (v1) using the solved glyph-code map."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
mp = pickle.load(open(_ptp_config.value('input_7c6b603197'), 'rb'))['mapping']
main = pickle.load(open(_ptp_config.value('input_d8b732ab93'), 'rb'))

def dec(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except Exception:
                    pass
                m += 2
                continue
        o.append(mp.get(x, ''))
        m += 1
    return ''.join(o)
lines = []
unk_lines = 0
total_unk = 0
total_ch = 0
for b in main:
    raw = b
    n_unk = sum((1 for x in raw if not (129 <= x <= 159 or 224 <= x <= 239) and x not in mp))
    total_unk += n_unk
    s = dec(b).strip()
    total_ch += len(s)
    if not s:
        continue
    lines.append(s)
print('lines', len(lines), 'chars', total_ch, 'unknown-code occurrences', total_unk)
with open(_ptp_config.value('input_21570fc0bc'), 'w', encoding='utf-8-sig') as f:
    for l in lines:
        f.write(l + '\n')
print('written')
