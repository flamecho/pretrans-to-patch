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
ENDCH = '」』）。！？…―、'

def pairs(gap):
    out = []
    for f in sorted(glob.glob(_ptp_config.value('input_ebc448518f'))):
        d, ins = load(f)
        n = len(ins)
        for i, (p, ic, op, np_, ln) in enumerate(ins):
            if op != gap:
                continue
            prev = nxt = None
            for j in range(i - 1, max(-1, i - 9), -1):
                if ins[j][2] in TEXT:
                    prev = rec(d, ins[j][0], 0, ins[j][4])
                    if prev:
                        break
            for j in range(i + 1, min(n, i + 9)):
                if ins[j][2] in TEXT:
                    nxt = rec(d, ins[j][0], 0, ins[j][4])
                    if nxt:
                        break
            if prev and nxt:
                out.append((f, prev, nxt))
    return out
for gap in (84272, 84336):
    ps = pairs(gap)
    cut = [x for x in ps if x[1].rstrip()[-1] not in ENDCH]
    print('gap', hex(gap), 'pairs', len(ps), 'mid-sentence', len(cut))
    for f, a, b in cut[:8]:
        print('    ', a[-30:], '||', b[:30])
