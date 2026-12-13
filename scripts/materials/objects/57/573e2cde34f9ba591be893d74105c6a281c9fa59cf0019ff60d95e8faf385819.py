"""Print a window of messages around occurrences of a code."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_a4d6c18108'))
import emit_final as E
msgs = pickle.load(open(E.SRC, 'rb'))
lines = []
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG:
        continue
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
    if hi >= 3:
        continue
    s = E.decode(b)[0].strip()
    if not s:
        continue
    lines.append((i, mid, s, b))

def hits(code):
    out = []
    for k, (i, mid, s, b) in enumerate(lines):
        m = 0
        n = len(b)
        while m < n:
            x = b[m]
            if E.is_lead(x):
                if m + 1 < n:
                    try:
                        b[m:m + 2].decode('cp932')
                        m += 2
                        continue
                    except Exception:
                        pass
                m += 1
                continue
            if x == 126:
                m += 2 if m + 1 < n else 1
                continue
            if x == 103:
                m += 2 if m + 1 < n else 1
                continue
            if x == code:
                out.append(k)
                break
            m += 1
    return out
code = int(sys.argv[1], 16)
W = int(sys.argv[2]) if len(sys.argv) > 2 else 7
START = int(sys.argv[3]) if len(sys.argv) > 3 else 0
MAXW = int(sys.argv[4]) if len(sys.argv) > 4 else 14
ks = hits(code)
print('### 0x%02X : %d messages' % (code, len(ks)))
shown = set()
for k in ks[START:START + MAXW]:
    lo = max(0, k - W)
    hi = min(len(lines), k + W + 1)
    key = (lo, hi)
    if key in shown:
        continue
    shown.add(key)
    print('-' * 70)
    for j in range(lo, hi):
        i, mid, s, b = lines[j]
        mark = ' <<<' if j == k else ''
        print('  [%5d] mid=%-6d %s%s' % (i, mid, s[:95], mark))
