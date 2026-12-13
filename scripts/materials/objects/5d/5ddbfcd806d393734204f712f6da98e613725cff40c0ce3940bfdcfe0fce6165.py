"""Show every message where 0x04 / 0x05 does NOT sit at the expected boundary."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_89a9962087'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
LIM = int(sys.argv[1]) if len(sys.argv) > 1 else 20

def garbage(b):
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    return hi >= 2

def units(b):
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            out.append((m, 2, 'sjis'))
            m += 2
            continue
        if x == 126 and m + 1 < n:
            out.append((m, 2, 'VAR'))
            m += 2
            continue
        if x == 103:
            ln = 2 if m + 1 < n and b[m + 1] in E.NAMEFORM else 1
            out.append((m, ln, 'NAME'))
            m += ln
            continue
        if x in E.DROP2B:
            out.append((m, 2, 'CTRL2'))
            m += 2
            continue
        if x in (122, 116):
            out.append((m, 2, 'PARTNER'))
            m += 2
            continue
        out.append((m, 1, '%02x' % x))
        m += 1
    return out
for code in (4, 5):
    print('################ 0x%02X 异常位置 ################' % code)
    shown = 0
    for mid, b in msgs:
        if mid in E.NONDIALOG or garbage(b):
            continue
        us = units(b)
        for k, (off, ln, kind) in enumerate(us):
            if kind != '%02x' % code:
                continue
            at_start = k == 0 or (k > 0 and us[k - 1][2] in ('5a', '04', '05'))
            at_end = k == len(us) - 1
            after_var = k > 0 and us[k - 1][2] in ('VAR', 'NAME', 'PARTNER')
            ok = (at_start if code == 4 else at_end) or after_var
            if ok:
                continue
            print('  mid=%-6d pos=%d/%d prev=%s' % (mid, k, len(us), us[k - 1][2] if k else '-'))
            print('     RAW: %s' % ' '.join(('%02x' % z for z in b)))
            print('     DEC: %s' % E.decode(b)[0].strip()[:80])
            shown += 1
        if shown >= LIM:
            break
    print()
