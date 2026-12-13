raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections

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
            r = None
            if len(p) > 18:
                vl = struct.unpack_from('<H', p, 10)[0]
                q = 12 + vl
                if 2 < vl < 80 and q + 2 < len(p):
                    for k in range(q + 2, len(p) - 2):
                        tl = struct.unpack_from('<H', p, k)[0]
                        if 0 < tl < len(p) and k + 2 + tl < len(p) and (p[k + 2 + tl] == 0) and (0 <= len(p) - (k + 2 + tl) - 1 <= 3):
                            r = (p[12:12 + vl - 1], p[q + 2:k], p[k + 2:k + 2 + tl])
                            break
            if r:
                out.append(r)
            else:
                bad += 1
        o += sz
    return (out, bad)
fs = sorted(glob.glob(_ptp_config.value('input_a3902f19f5')))
tot = 0
bad = 0
samp = []
for f in fs:
    m, b_ = msgs(open(f, 'rb').read())
    tot += len(m)
    bad += b_
    if len(samp) < 10:
        samp += m[:10 - len(samp)]
print('msgs', tot, 'bad', bad)
for v, n, t in samp[:6]:
    print('%-12s|%-10s|%s' % (v.decode('cp932', 'replace'), n.decode('cp932', 'replace'), t.decode('cp932', 'replace')))
