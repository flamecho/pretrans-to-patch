"""Render the opening messages with the newly recovered punctuation and print them
next to the user-supplied ground truth."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_b179197741'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = {0, 1, 2, 3, 4, 10, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
msgs = pickle.load(open(_ptp_config.value('input_a5e606a033'), 'rb'))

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
rows = []
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    s = E.decode(b)[0].strip()
    if not s:
        continue
    rows.append((i, mid, b, s))
TARGETS = _ptp_config.value('text_data_9136345ef2').split('\n')
for k, (i, mid, b, s) in enumerate(rows[:len(TARGETS)]):
    want = TARGETS[k]
    flag = 'OK ' if s == want else '>> '
    print('%-3s [%5d] %s' % (flag, i, s))
    if s != want:
        print('        真: %s' % want)
