"""Emit Haruka1 Ultimate full script from MESSAGES (correct extraction) + calibrated map."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
msgs = pickle.load(open(_ptp_config.value('input_7a892d074d'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_34506f811a'), 'rb'))['mapping']

def dec(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except:
                    o.append('�')
                m += 2
                continue
            o.append('�')
            m += 1
            continue
        c = mp.get(x)
        if c is None:
            o.append('[%02x]' % x)
        else:
            o.append(c)
        m += 1
    return ''.join(o)
lines = []
unk_total = 0
err_total = 0
for mid, b in msgs:
    s = dec(b).strip()
    if not s:
        continue
    n_unk = sum((1 for x in b if not (129 <= x <= 159 or 224 <= x <= 239) and x not in mp))
    unk_total += n_unk
    err_total += s.count('�')
    lines.append(s)
print('total messages:', len(msgs))
print('non-empty lines:', len(lines))
print('unknown-code occurrences:', unk_total)
print('cp932-decode-error chars:', err_total)
bad = sum((1 for l in lines if '[' in l or '�' in l))
print('lines with leftover [xx] or FFFD:', bad)
with open(_ptp_config.value('input_be7c9a0011'), 'w', encoding='utf-8-sig') as f:
    for l in lines:
        f.write(l + '\n')
print(_ptp_config.value('input_398a980b5c'))
print('\n--- first 30 decoded lines ---')
for i, l in enumerate(lines[:30]):
    print('%2d: %s' % (i, l))
