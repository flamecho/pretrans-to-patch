raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
PY = _ptp_config.value('input_cc2b096c54')

def parse(path, reclen=12, hdr=8):
    d = open(path, 'rb').read()
    cnt = struct.unpack('<H', d[0:2])[0]
    recs = []
    off = hdr
    while off + reclen <= len(d):
        recs.append(struct.unpack('<6H', d[off:off + reclen]))
        off += reclen
    return (cnt, recs, d)
for p in ['out1/FontData.l', 'out1/FullFontData.l', 'out1/IndDivFontData.l']:
    cnt, recs, d = parse(p)
    print('=== %s  size=%d  hdr_count=%d  recs=%d  尾余=%d  ===' % (p, len(d), cnt, len(recs), len(d) - 8 - recs.__len__() * 12))
    print('  hdr bytes:', d[:16].hex(' '))
    cols = [[r[k] for r in recs] for k in range(6)]
    for k in range(6):
        c = cols[k]
        mono = all((c[i + 1] >= c[i] for i in range(len(c) - 1)))
        print('   field%d  min=%d max=%d monotonic=%s  first10=%s' % (k, min(c), max(c), mono, c[:10]))
    print('  idx 0..120 :')
    line = []
    for i, r in enumerate(recs[:121]):
        ch = chr(r[0]) if r[0] >= 32 else '?'
        line.append('%d=%s' % (i, ch))
    print('   ', ' '.join(line))
    print()
