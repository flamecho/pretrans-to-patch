raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections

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
hist = collections.Counter()
lenhist = collections.Counter()
big = []
for f in sorted(glob.glob(_ptp_config.value('input_6b3793bd54'))):
    d, ins = load(f)
    cur = []
    for p, ic, op, np_, ln in ins:
        if op in TEXT:
            s = rec(d, p, 0, ln)
            if s:
                cur.append(s)
        elif op == 500:
            if cur:
                hist[len(cur)] += 1
                for s in cur:
                    lenhist[len(s)] += 1
                if len(cur) >= 6:
                    big.append((f.split('\\')[-1], len(cur), cur[:6]))
                cur = []
print('lines-per-click', hist.most_common(12))
print('text-push length top', lenhist.most_common(8))
print('big groups', len(big))
for b in big[:5]:
    print(b[0], b[1], [x[:24] for x in b[2]])
