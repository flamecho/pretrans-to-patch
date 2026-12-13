raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
P = _ptp_config.value('input_0cce3a68df')

def parse(path, reclen=12, hdr=8):
    d = open(path, 'rb').read()
    cnt = struct.unpack('<H', d[0:2])[0]
    return (cnt, [struct.unpack('<6H', d[o:o + reclen]) for o in range(hdr, len(d) - reclen + 1, reclen)])
for p, npage in [('out1/FontData.l', 10), ('out1/FullFontData.l', 18)]:
    cnt, recs = parse(p)
    print('===', p, 'recs', cnt)
    from collections import defaultdict
    g = defaultdict(list)
    for r in recs:
        g[r[5]].append(r)
    print(' pages:', sorted(g.keys()))
    k = sorted(g.keys())[0]
    print(' page0 前12条:', [(r[1], r[2], r[3]) for r in g[k][:12]])
    ys = sorted(set((r[2] for r in g[k])))
    print(' page0 field2 取值:', ys[:20], '... 共', len(ys))
    dy = [ys[i + 1] - ys[i] for i in range(min(8, len(ys) - 1))]
    print('   field2 步长:', dy)
    print(' page0 条数:', len(g[k]))
