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
nxt = collections.Counter()
for f in sorted(glob.glob(_ptp_config.value('input_e242068210'))):
    d, ins = load(f)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        if op == 500 and i + 1 < len(ins):
            nxt[ins[i + 1][2]] += 1
print('after 0x1f4:', [(hex(k), v) for k, v in nxt.most_common(12)])
cases = []
for f in sorted(glob.glob(_ptp_config.value('input_e242068210'))):
    d, ins = load(f)
    for i, (p, ic, op, np_, ln) in enumerate(ins):
        if op != 84272:
            continue
        prev_t = nxt_t = None
        pn = pf = False
        for j in range(i - 1, max(-1, i - 8), -1):
            o = ins[j][2]
            if o == 84584:
                prev_t = rec(d, ins[j][0], 0, ins[j][4])
                break
            if o == 84432:
                pn = True
        for j in range(i + 1, min(len(ins), i + 8)):
            o = ins[j][2]
            if o == 84584:
                nxt_t = rec(d, ins[j][0], 0, ins[j][4])
                break
            if o == 84432:
                pn = True
        if prev_t and nxt_t:
            cases.append((f, i, prev_t, nxt_t, pn))
print('0x14930 between texts:', len(cases))
withnm = [c for c in cases if c[4]]
nonm = [c for c in cases if not c[4]]
print(' has nameplate between:', len(withnm), ' none:', len(nonm))
for c in nonm[:12]:
    print('   ', c[2][-30:], '||', c[3][:30])
for c in withnm[:6]:
    print('  NM', c[2][-25:], '||', c[3][:25])
