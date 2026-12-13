raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_d21bcca2de'))
from confirmed import C
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except:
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

def gi_of(ch):
    for p, c in pos.items():
        if c == ch:
            return p + 1
    return None
items = sorted(((code, gi_of(ch), ch) for code, ch in C.items() if gi_of(ch)))
print('confirmed sorted:')
for code, gi, ch in items:
    print('0x%02x gi=%d %s' % (code, gi, ch))
prev = None
ok = True
for code, gi, ch in items:
    if prev is not None and gi < prev:
        print('NONMONOTONIC at 0x%02x' % code)
        ok = False
    prev = gi
print('monotonic:', ok)
