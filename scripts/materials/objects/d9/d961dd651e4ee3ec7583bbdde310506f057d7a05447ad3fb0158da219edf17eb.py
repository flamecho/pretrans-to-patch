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
RE_LBL = re.compile('^[a-zA-Z_][a-zA-Z0-9_]{0,20}$')
ops = collections.Counter()
labels = collections.Counter()
for f in sorted(glob.glob(_ptp_config.value('input_0021f8b746'))):
    d, ins = load(f)
    for p, ic, op, np_, ln in ins:
        for k in range(np_):
            s = rec(d, p, k, ln)
            if s and RE_LBL.match(s):
                labels[s] += 1
                ops[op] += 1
print('label-like params by op:', [(hex(k), v) for k, v in ops.most_common(15)])
print('labels sample:', labels.most_common(25))
print('label count distinct', len(labels))
