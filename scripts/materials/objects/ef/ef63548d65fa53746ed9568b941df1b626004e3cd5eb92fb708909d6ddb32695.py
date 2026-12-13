"""Show raw byte context for one or more codes using the latest extraction."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_5547669f24'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = {0, 1, 2, 3, 4, 10, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
msgs = pickle.load(open(_ptp_config.value('input_cd7a7180f2'), 'rb'))
import os
LIM = int(os.environ.get('LIM', '12'))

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

def positions(b, code):
    """offsets where `code` occurs as a real code unit (not a SJIS/7e argument)."""
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x == code:
            out.append(m)
        m += 1
    return out
for h in sys.argv[1:]:
    code = int(h, 16)
    hits = []
    for mid, b in msgs:
        if mid in E.NONDIALOG:
            continue
        if garbage(b):
            continue
        ps = positions(b, code)
        if ps:
            hits.append((mid, b, ps))
    print('================ 0x%02X : %d messages ================' % (code, len(hits)))
    for mid, b, ps in hits[:LIM]:
        s = E.decode(b)[0]
        for p in ps[:3]:
            lo = max(0, p - 14)
            hi = min(len(b), p + 14)
            ctx = E.decode(b[lo:p])[0] + '【%02X】' % code + E.decode(b[p + 1:hi])[0]
            print('  mid=%-6d %s' % (mid, ctx))
            print('              RAW: %s' % ' '.join(('%02x' % z for z in b[lo:hi])))
    print()
