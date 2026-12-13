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
TARGET = {84584: 'A', 84648: 'B', 84616: 'C', 84496: 'D', 84464: 'E', 40868: 'F', 84672: 'G', 84520: 'H', 84336: 'I', 84272: 'J'}
shown = collections.Counter()
for f in sorted(glob.glob(_ptp_config.value('input_adc75204c0')))[10:14]:
    d, ins = load(f)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        if op in TARGET and op in (84464, 84496, 40868, 84648, 84616, 84672, 84520) and (shown[op] < 4):
            ss = [rec(d, p, k, ln) for k in range(np_)]
            if not any((s and re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', s) for s in ss)):
                continue
            ctx = []
            for j in range(max(0, i - 3), min(len(ins), i + 4)):
                ctx.append(hex(ins[j][2]))
            print('%s %-6s np=%d ln=%d %s' % (TARGET[op], hex(op), np_, ln, [s[:40] if s else s for s in ss]))
            print('     ctx', ' '.join(ctx))
            shown[op] += 1
