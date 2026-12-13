"""Context viewer for unknown single codes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
from collections import Counter, defaultdict
msgs = pickle.load(open(_ptp_config.value('input_51111b2d84'), 'rb'))
NONDIALOG = {8192, 16640, 38928, 40960}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
OFF = {14: 270, 15: 271, 16: 272, 17: 273, 18: 274}
for c in range(19, 32):
    OFF[c] = 274
for c in range(33, 87):
    OFF[c] = 273
OFF[87] = 274
OFF[88] = 276
OFF[89] = 276
TABLE = {c: GP.get(c + o) for c, o in OFF.items()}
SPECIAL = {5: '～', 6: '、', 10: '、', 12: 'ー', 13: '…'}
DROP = {1, 2, 3, 4, 7, 8, 9, 32}

def dec(b, pair7e=False):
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
        if x == 126 and pair7e and (m + 1 < len(b)):
            out.append('〖%02X〗' % b[m + 1])
            m += 2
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

def show(code, n=8, width=100):
    print('===== code 0x%02x =====' % code)
    k = 0
    for mid, b in msgs:
        if mid in NONDIALOG:
            continue
        if code in b:
            print('   mid=%d %s' % (mid, dec(b, pair7e=False)[:width]))
            k += 1
            if k >= n:
                break
if __name__ == '__main__':
    for a in sys.argv[1:]:
        show(int(a, 16))
