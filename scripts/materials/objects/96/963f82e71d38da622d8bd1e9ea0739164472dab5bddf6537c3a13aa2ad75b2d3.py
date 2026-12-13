raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections, re, sys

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
files = sorted(glob.glob(_ptp_config.value('input_c4e2d3ffe2')))
prev1 = collections.Counter()
nxt1 = collections.Counter()
cnt = collections.Counter()
for f in files:
    d, ins = load(f)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        cnt[op] += 1
        if op in (84272, 84336, 84736, 85380, 500):
            prev1[op, ins[i - 1][2] if i else -1] += 1
            nxt1[op, ins[i + 1][2] if i + 1 < len(ins) else -1] += 1
print('counts', {hex(k): v for k, v in cnt.items() if k in (84272, 84336, 84736, 85380, 500)})
for op in (84272, 84336, 84736, 85380):
    print('=== op', hex(op))
    print('  prev', [(hex(k[1]), v) for k, v in prev1.items() if k[0] == op][:0])
    print('  next:', sorted([(hex(k[1]), v) for k, v in nxt1.items() if k[0] == op], key=lambda x: -x[1])[:6])
    print('  prev:', sorted([(hex(k[1]), v) for k, v in prev1.items() if k[0] == op], key=lambda x: -x[1])[:6])
