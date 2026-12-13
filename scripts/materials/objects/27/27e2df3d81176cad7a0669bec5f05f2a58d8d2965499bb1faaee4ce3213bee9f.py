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

def raw_vals(d, p, np_, ln):
    out = []
    for k in range(np_):
        q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
        if p < q < p + ln and q + 16 <= len(d):
            a, b, c, L = struct.unpack_from('<4I', d, q)
            out.append(('ptr', q, a, b, c, L))
        else:
            out.append(('val', q))
    return out
JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
for op in (77864, 77636, 77668, 77700, 77896, 77928):
    print('=====', hex(op))
    shown = 0
    for f in sorted(glob.glob(_ptp_config.value('input_08b67757c4'))):
        d, ins = load(f)
        for i, (p, ic, o, np_, ln) in enumerate(ins):
            if o != op or shown >= 3:
                continue
            ss = [rec(d, p, k, ln) for k in range(np_)]
            if not any((s and JP.search(s) for s in ss)):
                continue
            print(' np=%d len=%d ss=%s' % (np_, ln, [s[:40] if s else s for s in ss]))
            print(' raw', raw_vals(d, p, np_, ln))
            print(' ctx', ' '.join((hex(ins[j][2]) for j in range(max(0, i - 4), min(len(ins), i + 6)))))
            print(' file', f.split('\\')[-2] + '/' + f.split('\\')[-1])
            shown += 1
            if shown >= 3:
                break
