"""Solve 0x6C by same-prefix variant search: for every message containing the code,
find other messages that share the decoded prefix and show what they have instead."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_470f447cd7'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = {0, 1, 2, 3, 4, 10, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
E.LOOK_NEXT = {k: v for k, v in E.LOOK_NEXT.items() if k != 108}
TARGET = int(sys.argv[1], 16) if len(sys.argv) > 1 else 108
E.VAR1 = {TARGET}
MARK = '〓'
msgs = pickle.load(open(_ptp_config.value('input_7f4c9ec054'), 'rb'))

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
texts = []
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    s = E.decode(b)[0].strip()
    if s:
        texts.append((mid, b, s))
MINPRE = 4
for mid, b, s in texts:
    if MARK not in s:
        continue
    p = s.index(MARK)
    pre = s[:p]
    if len(pre) < MINPRE:
        continue
    print('=== mid=%d  %s' % (mid, s[:70]))
    n = 0
    for m2, b2, s2 in texts:
        if m2 == mid and b2 == b:
            continue
        if not s2.startswith(pre):
            continue
        print('     变体 mid=%-6d %s' % (m2, s2[:70]))
        n += 1
        if n >= 4:
            break
    if n == 0:
        print('     (无变体)')
