"""Highlight standalone codes in decoded messages (proper tokenization)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, sys
from collections import Counter, defaultdict
import viewctx as V
msgs = V.msgs
NONDIALOG = V.NONDIALOG
TABLE = V.TABLE
SPECIAL = V.SPECIAL
DROP = V.DROP
is_lead = V.is_lead

def dec_hl(b, targets, var7e=True):
    """Decode; render target standalone codes as ⟦XX⟧, var refs as 《7E:XX》."""
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if is_lead(x):
            try:
                out.append(b[m:m + 2].decode('cp932'))
            except Exception:
                out.append('▩')
            m += 2
            continue
        if x == 126 and var7e and (m + 1 < len(b)):
            out.append('《7E:%02X》' % b[m + 1])
            m += 2
            continue
        if x in targets:
            out.append('⟦%02X⟧' % x)
            m += 1
            continue
        if x in DROP:
            m += 1
            continue
        if x in SPECIAL:
            out.append(SPECIAL[x])
            m += 1
            continue
        if x in TABLE and TABLE[x]:
            out.append(TABLE[x])
            m += 1
            continue
        out.append('{%02x}' % x)
        m += 1
    return ''.join(out)

def standalone_present(b, code):
    m = 0
    while m < len(b):
        x = b[m]
        if is_lead(x):
            m += 2
            continue
        if x == 126 and m + 1 < len(b):
            m += 2
            continue
        if x == code:
            return True
        m += 1
    return False
if __name__ == '__main__':
    codes = [int(a, 16) for a in sys.argv[1:]]
    T = set(codes)
    for code in codes:
        print('================ 0x%02X ================' % code)
        k = 0
        for idx, (mid, b) in enumerate(msgs):
            if mid in NONDIALOG:
                continue
            if standalone_present(b, code):
                print('  [%d] %s' % (idx, dec_hl(b, T)))
                k += 1
                if k >= 12:
                    break
        print()
