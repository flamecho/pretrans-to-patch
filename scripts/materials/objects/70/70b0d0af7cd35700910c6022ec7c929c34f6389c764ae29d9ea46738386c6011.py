"""Dump a window of messages around a given message-index."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_63355aa2d6'))
import emit_v3 as E
msgs = pickle.load(open(E.SRC, 'rb'))
IDX = [int(x) for x in sys.argv[1:]]
W = int(sys.argv[-1]) if False else 6

def full(b):
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x) and m + 1 < n:
            try:
                out.append(b[m:m + 2].decode('cp932'))
                m += 2
                continue
            except Exception:
                pass
        if x == 126 and m + 1 < n:
            out.append('〔%s〕' % (E.VT[b[m + 1]] if b[m + 1] < len(E.VT) else '?'))
            m += 2
            continue
        if x == 103:
            out.append('〔主〕')
            m += 2 if m + 1 < n else 1
            continue
        if x == 122:
            out.append('〔同〕')
            m += 2 if m + 1 < n else 1
            continue
        if x in E.MACRO:
            out.append('〔%s〕' % E.MACRO[x])
            m += 1
            continue
        if x in E.SPECIAL:
            out.append(E.SPECIAL[x])
            m += 1
            continue
        if x in E.TABLE and E.TABLE[x]:
            out.append(E.TABLE[x])
            m += 1
            continue
        if x in E.VAR1:
            out.append('〓')
            m += 1
            continue
        if x in E.DROP1:
            m += 1
            continue
        if x in E.DROP2:
            m += 1
            continue
        out.append('‹%02X›' % x)
        m += 1
    return ''.join(out)
for t in IDX:
    print('#' * 70)
    print('### around idx', t)
    for i in range(max(0, t - 5), min(len(msgs), t + 7)):
        mid, b = msgs[i]
        mark = '>>' if i == t else '  '
        print('%s[%6d] mid=%-6d %s' % (mark, i, mid, full(b)[:88]))
