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
JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')
samples = []
for f in sorted(glob.glob(_ptp_config.value('input_c2800bf951'))):
    d, ins = load(f)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        if op == 84736:
            s = rec(d, p, 0, ln)
            if s and JP.search(s):
                samples.append((f, i, s))
print('0x14b00 jp samples', len(samples))
for s in samples[:15]:
    print('  ', s[2][:80].replace('\n', '\\n'))
f = _ptp_config.value('input_252fbecd0e')
d, ins = load(f)
print('=== run around 0x14930 #3')
idxs = [i for i, x in enumerate(ins) if x[2] == 84272]
i0 = idxs[2]
for i in range(i0 - 10, i0 + 12):
    p, ic, op, np_, ln = ins[i]
    ss = [rec(d, p, k, ln) for k in range(np_)]
    print('%4d %-5s %-8s %s' % (i, 'call' if ic else 'bi', hex(op), str([s[:45] for s in ss if s])[:110]))
