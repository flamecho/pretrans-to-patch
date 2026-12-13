raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re
DATA = _ptp_config.value('input_b1625f3d34')

def gen(blk):
    ofs_low, ofs_high, ss, sl = struct.unpack('<HHHH', blk)
    off = 2048 * ((ofs_high & 61440) << 4 | ofs_low)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)
hed = open(DATA + 'allpac.hed', 'rb').read()
mrg = open(DATA + 'allpac.mrg', 'rb').read()
nam_raw = open(DATA + 'allpac.nam', 'rb').read()
print('mrg head', mrg[:16].hex(), repr(mrg[:8]))
print('hed entries', len(hed) // 8)
names = []
for i in range(0, len(nam_raw), 32):
    rec = nam_raw[i:i + 32]
    names.append(rec[:30].rstrip(b'\x00').decode('cp932', 'replace'))
print('nam entries', len(names))
for i, nm in enumerate(names):
    u = nm.upper()
    if any((p in u for p in ['DICTION', 'KAISOU', 'HELP', 'TUTO', 'MANUAL', 'EXPLAIN', 'GUIDE', 'TIPS', 'JITEN', 'ZITEN', '.TXT', 'TEXT'])):
        print('  nam[%d] = %r' % (i, nm))
for i in [0, 1, 2, 3, 4]:
    off, size = gen(hed[i * 8:i * 8 + 8])
    print('hed[%d] @0x%X sz=%d nam=%r head=%s' % (i, off, size, names[i], mrg[off:off + 8].hex()))
for i, nm in enumerate(names):
    if nm.upper().startswith('DICTION'):
        off, size = gen(hed[i * 8:i * 8 + 8])
        open(_ptp_config.value('input_54dcab0142'), 'wb').write(mrg[off:off + size])
        print('extracted DICTIONARY.MRG from index', i, 'off', hex(off), 'size', size)
        print('head', mrg[off:off + 24].hex(), repr(mrg[off:off + 8]))
