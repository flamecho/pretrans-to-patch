"""Among messages starting with 0x5A, how many contain anything besides ellipsis?"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_fe53866a95'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = {0, 1, 2, 3, 4, 10, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
msgs = pickle.load(open(_ptp_config.value('input_c7f9490f27'), 'rb'))

def garbage(b):
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    return hi >= 3
ALLOW = set('…。？！、 \u3000')
n = 0
nrich = 0
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    if not b or b[0] != 90:
        continue
    n += 1
    s = E.decode(b)[0].strip()
    extra = [c for c in s if c not in ALLOW]
    if extra:
        nrich += 1
        if nrich <= 25:
            print('mid=%-6d %s' % (mid, s))
            print('         RAW: %s' % ' '.join(('%02x' % z for z in b)))
print()
print('messages starting with 5A:', n, ' with non-ellipsis text:', nrich)
