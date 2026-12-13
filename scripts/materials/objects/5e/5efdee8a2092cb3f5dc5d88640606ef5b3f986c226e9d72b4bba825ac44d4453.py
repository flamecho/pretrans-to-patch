"""Debug: parse entry 3099 keeping byte offsets, then dump the bytecode around
suspiciously long output lines (choice blocks)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_e5268397e6'))
from cdar2 import CDAR
import h3l_extract as H
arc = CDAR('DATA.BIN')
tables = H.Tables(arc.data(H.WORD_IDX), arc.data(H.MATRIX_IDX))
blob = arc.data(H.SCRIPT_IDX)
n = len(blob)
out = []
cur = []
i = 0
speaker = 0
names = 0
start = None

def flush(end):
    global names, start
    s = ''.join(cur).strip()
    if s and s != H.PLACEHOLDER and (not H.RE_BAD_ASCII.search(s)) and (names < 3):
        out.append((s, start, end))
    cur.clear()
    names = 0
    start = None
while i < n:
    c = blob[i]
    if c == 32 and i + 2 <= n:
        L = blob[i + 1]
        if 1 <= L <= 600 and i + 2 + L <= n:
            t = H._valid(H.decode_text(blob[i + 2:i + 2 + L]))
            if t is not None:
                j = i + 2 + L
                if j + 3 <= n and blob[j] == 71 and (blob[j + 2] == 0):
                    i = j + 3
                    continue
                if start is None:
                    start = i
                cur.append(t)
                i = j
                continue
        i += 1
        continue
    if c == 37 and i + 3 <= n:
        vid = blob[i + 1] | blob[i + 2] << 8
        if vid in tables.words:
            if start is None:
                start = i
            cur.append(tables.words[vid])
        i += 3
        continue
    if c == 93 and i + 3 <= n and (blob[i + 2] == 0):
        xx = blob[i + 1]
        if xx == 0:
            i += 3
            continue
        if xx == 13:
            if i + 6 <= n and blob[i + 3] == 91 and (blob[i + 5] == 0):
                r = blob[i + 4] - 21
                if 0 <= r < 24:
                    speaker = r
                i += 6
            else:
                i += 3
            continue
        if xx == 23:
            if i + 6 <= n and blob[i + 3] == 91 and (blob[i + 5] == 0):
                nm = tables.addr(speaker, blob[i + 4] - 21)
                if nm and (not cur or cur[-1] != nm):
                    if start is None:
                        start = i
                    cur.append(nm)
                    names += 1
                i += 6
            else:
                i += 3
            continue
        if xx in (12, 14, 27, 29, 34):
            i += 6 if i + 6 <= n and blob[i + 3] == 91 else 3
            continue
        if xx in (1, 2, 3, 5, 6):
            flush(i)
            i += 3
            continue
        i += 3
        continue
    i += 1
flush(i)
print('total', len(out))
longs = [(s, a, b) for s, a, b in out if len(s) > 130]
print('long(>130):', len(longs))
for s, a, b in longs[:4]:
    print('=== len=%d off=0x%x..0x%x' % (len(s), a, b))
    print('   ', s[:150])
