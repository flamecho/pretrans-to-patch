"""Dump exact raw bytes for specific message indices."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_86f01bcd1e'))
import emit_v3 as E
msgs = pickle.load(open(E.SRC, 'rb'))
IDX = [int(x) for x in sys.argv[1:]]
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
            bb = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = bb.find(b'\x1b$B')
        if i < 0:
            continue
        body = bb[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
for i in IDX:
    mid, b = msgs[i]
    print('=== idx=%d mid=%d len=%d' % (i, mid, len(b)))
    print('  RAW:', ' '.join(('%02x' % y for y in b)))
    parts = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x) and m + 1 < n:
            try:
                ch = b[m:m + 2].decode('cp932')
                parts.append('%s(=%02x%02x)' % (ch, x, b[m + 1]))
                m += 2
                continue
            except Exception:
                pass
        if x == 126 and m + 1 < n:
            parts.append('§VAR%02x' % b[m + 1])
            m += 2
            continue
        if x in E.TABLE and E.TABLE[x]:
            parts.append('%s(=%02x)' % (E.TABLE[x], x))
            m += 1
            continue
        if x in E.SPECIAL:
            parts.append('%s(=%02x)' % (E.SPECIAL[x], x))
            m += 1
            continue
        parts.append('[%02x]' % x)
        m += 1
    print('  ANN:', ' '.join(parts))
    print()
