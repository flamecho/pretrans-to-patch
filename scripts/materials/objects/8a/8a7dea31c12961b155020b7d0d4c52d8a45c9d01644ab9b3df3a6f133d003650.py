raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, os, collections

def msgs(b):
    o = 0
    out = []
    bad = 0
    while o + 4 <= len(b):
        t, sz = struct.unpack_from('<HH', b, o)
        if sz < 4 or o + sz > len(b):
            break
        if t == 16:
            p = b[o + 4:o + sz]
            ok = None
            if len(p) > 16:
                vl = struct.unpack_from('<H', p, 10)[0]
                q = 12 + vl
                if q + 2 <= len(p):
                    nl = struct.unpack_from('<H', p, q)[0]
                    for dd in (0, -1, 1, -2, 2):
                        n = nl + dd
                        s = q + 2 + n
                        if s + 2 > len(p):
                            continue
                        tl = struct.unpack_from('<H', p, s)[0]
                        if p[-1] == 0 and 0 <= len(p) - (s + 2 + tl + 1) <= 3:
                            ok = (p[12:12 + vl - 1], p[q + 2:q + 2 + n], p[s + 2:s + 2 + tl])
                            break
            if ok:
                out.append(ok)
            else:
                bad += 1
        o += sz
    return (out, bad)
fs = sorted(glob.glob(_ptp_config.value('input_0a3341f1d2')))
tot = 0
bad = 0
samp = []
for f in fs:
    m, b_ = msgs(open(f, 'rb').read())
    tot += len(m)
    bad += b_
    if len(samp) < 14:
        samp += m[:14 - len(samp)]
print('msgs', tot, 'bad', bad)
for v, n, t in samp:
    print('%-12s | %-12s | %s' % (v.decode('cp932', 'replace'), n.decode('cp932', 'replace'), t.decode('cp932', 'replace')))
