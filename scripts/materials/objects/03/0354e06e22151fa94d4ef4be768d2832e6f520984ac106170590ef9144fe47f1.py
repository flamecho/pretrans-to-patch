"""Hypothesis: gi = code + off(code), where off ramps 270..274 over 0x0e..0x12,
then 274 for 0x13..0x20, then 273 for 0x21..0x59, with special cases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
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

def off(code):
    if code in (14,):
        return 270
    if code in (15,):
        return 271
    if code in (16,):
        return 272
    if code in (17,):
        return 273
    if code in (18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32):
        return 274
    if 33 <= code <= 89:
        return 273
    return None
msgs = pickle.load(open(_ptp_config.value('input_ba5cb38081'), 'rb'))

def dec(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                out.append(b[m:m + 2].decode('cp932'))
            except Exception:
                out.append('?')
            m += 2
            continue
        o = off(x)
        if o is None:
            out.append('[%02x]' % x)
        else:
            out.append(GP.get(x + o, '[%02x]' % x))
        m += 1
    return ''.join(out)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 25
shown = 0
for mid, b in msgs:
    s = dec(b)
    if len(s) < 6:
        continue
    print(s)
    shown += 1
    if shown >= n:
        break
