"""Reverse-engineer the CDAR entry-table layout for 遥か Ultimate's DATA.BIN.

Header: "CDAR" + u32 version(4) + u32 count(2837) + u32 ??? then records.
Find the stride/field layout by looking for a record that yields a valid zlib stream
of the sizes we already know (entry 1110 = 8192 bytes, entry 2706 = 2914048).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib
d = open(_ptp_config.value('input_2eac1df024'), 'rb').read()
print('size', len(d), 'magic', d[:4], 'ver', struct.unpack_from('<I', d, 4)[0], 'count', struct.unpack_from('<I', d, 8)[0])
n = struct.unpack_from('<I', d, 8)[0]
for stride in (8, 12, 16):
    for base in (12, 16, 20, 32):
        ok = 0
        for i in (0, 1, 1110, 2087, 2706):
            off = base + stride * i
            vals = struct.unpack_from('<%dI' % (stride // 4), d, off)
            for v in vals:
                if 0 < v < len(d):
                    ok += 1
        print('stride=%d base=0x%02X plausible=%d/%d' % (stride, base, ok, 5 * stride // 4))
print()
print('--- records for stride 12, base 0x0C ---')
for i in (0, 1, 2, 1110, 2087, 2706):
    off = 12 + 12 * i
    a, b, c = struct.unpack_from('<III', d, off)
    print('  i=%-5d @0x%06X  %10d %10d %10d' % (i, off, a, b, c))
print()
print('--- records for stride 16, base 0x0C ---')
for i in (0, 1, 2, 1110, 2087, 2706):
    off = 12 + 16 * i
    a, b, c, e = struct.unpack_from('<IIII', d, off)
    print('  i=%-5d @0x%06X  %10d %10d %10d %10d' % (i, off, a, b, c, e))
