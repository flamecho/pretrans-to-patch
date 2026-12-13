raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, sys

def gen(blk):
    ofs_low, ofs_high, ss, sl = struct.unpack('<HHHH', blk)
    off = 2048 * ((ofs_high & 61440) << 4 | ofs_low)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)

def parse_mrgd00(buf, base=0):
    assert buf[base:base + 6] == b'mrgd00', buf[base:base + 8]
    cnt = struct.unpack('<H', buf[base + 6:base + 8])[0]
    ds = 6 + 2 + cnt * 8
    ents = []
    for j in range(cnt):
        so, of, ssu, sz = struct.unpack('<HHHH', buf[base + 8 + j * 8:base + 16 + j * 8])
        rs = (ssu - 1) // 32 * 65536 + sz
        ro = base + ds + so * 2048 + of
        ents.append((ro, rs, so, of, ssu, sz))
    return (cnt, ds, ents)
path = _ptp_config.value('input_2b7de54ba7')
buf = open(path, 'rb').read()
print('size', len(buf))
cnt, ds, ents = parse_mrgd00(buf)
print('count', cnt, 'data_start', hex(ds))
for j, (ro, rs, so, of, ssu, sz) in enumerate(ents):
    print('  m%d real_off=0x%X real_size=%d (sector=%d off=%d ssu=%d sz=%d) head=%s' % (j, ro, rs, so, of, ssu, sz, buf[ro:ro + 16].hex()))
    print('      ascii:', repr(buf[ro:ro + 64]))
