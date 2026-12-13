raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections, re

def load(f):
    d = open(f, 'rb').read()
    exp = struct.unpack_from('<I', d, 32)[0]
    p = d.find(b'CODE_START_') + 12
    ins = []
    while p < exp:
        ic, op, np_, ln = struct.unpack_from('<4I', d, p)
        if ln < 16 or ln % 4 or p + ln > len(d) or (np_ > 256):
            break
        ins.append((p, ic, op, np_, ln))
        p += ln
    return (d, ins)

def rec(d, p, k, ln):
    q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
    if not p < q < p + ln or q + 16 > len(d):
        return None
    a, b, c, L = struct.unpack_from('<4I', d, q)
    if a != 0 or c != 1 or b != L // 4 or (L <= 0) or L % 4 or (L > 32768) or (q + 16 + L > len(d)):
        return None
    raw = d[q + 16:q + 16 + L]
    if not raw.endswith(b'\x00'):
        return None
    try:
        return raw.rstrip(b'\x00').decode('utf-8')
    except Exception:
        return None
TEXT = (84584, 84616, 84648)
NAME = (84432, 84464, 84496)
ENDCH = '」』）。！？…―'

def collect(f, gapop):
    """texts split by gapop (skip over 0x1f4 only)"""
    d, ins = load(f)
    res = []
    n = len(ins)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        if op != gapop:
            continue
        prev = None
        for j in range(i - 1, max(-1, i - 6), -1):
            if ins[j][2] in TEXT:
                prev = rec(d, ins[j][0], 0, ins[j][4])
                break
            if ins[j][2] in NAME or ins[j][2] != 500:
                break
        nxt = None
        for j in range(i + 1, min(n, i + 6)):
            if ins[j][2] in TEXT:
                nxt = rec(d, ins[j][0], 0, ins[j][4])
                break
            if ins[j][2] in NAME or ins[j][2] != 500:
                break
        if prev and nxt:
            res.append((prev, nxt))
    return res
for gap in (84272, 84336):
    tot = cut = 0
    ex = []
    for f in sorted(glob.glob(_ptp_config.value('input_81ff7f3167'))):
        for prev, nxt in collect(f, gap):
            tot += 1
            if prev.rstrip()[-1] not in ENDCH:
                cut += 1
                if len(ex) < 10:
                    ex.append((prev[-28:], nxt[:28]))
    print('gap', hex(gap), 'pairs', tot, 'mid-sentence', cut)
    for a, b in ex:
        print('    ', a, '||', b)
