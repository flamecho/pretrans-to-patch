raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re
EXE = _ptp_config.value('input_9de16dd935')
d = open(EXE, 'rb').read()
print('=== marker scan ===')
for kw in [b'Themida', b'themida', b'sarcheck', b'WinLicense', b'Oreans', b'Dtr', b'AlphaROM', b'.themida', b'alpha']:
    print(f'  {kw!r}: {d.count(kw)}')
base = 2134016
mz = base + 61
print('=== prefix 0..0x3d ===', d[base:base + 61].hex(' '), repr(d[base:base + 61]))
print('=== MZ at', hex(mz), '==', d[mz:mz + 2])
elf = struct.unpack_from('<I', d, mz + 60)[0]
print('e_lfanew', hex(elf), '-> PE at', hex(mz + elf), d[mz + elf:mz + elf + 4])
p = mz + elf
nsec = struct.unpack_from('<H', d, p + 6)[0]
optsz = struct.unpack_from('<H', d, p + 20)[0]
magic = struct.unpack_from('<H', d, p + 24)[0]
print('orig sections', nsec, 'optsz', optsz, 'magic', hex(magic))
oh = p + 24
ib, = struct.unpack_from('<I', d, oh + 28)
ep, = struct.unpack_from('<I', d, oh + 16)
soi, = struct.unpack_from('<I', d, oh + 56)
soh, = struct.unpack_from('<I', d, oh + 60)
print('orig ImageBase', hex(ib), 'EP', hex(ep), 'SizeOfImage', hex(soi), 'SizeOfHeaders', hex(soh))
dd = oh + (96 if magic == 267 else 112)
for i, nm in [(0, 'export'), (1, 'import'), (2, 'resource'), (12, 'iat')]:
    rva, sz = struct.unpack_from('<II', d, dd + i * 8)
    print(f'   dir[{i}] {nm}: rva={rva:#x} size={sz}')
so = p + 24 + optsz
print('=== original section table ===')
for i in range(nsec):
    o = so + i * 40
    name = d[o:o + 8]
    vsz, va, rsz, ro = struct.unpack_from('<IIII', d, o + 8)
    print(f'   {name!r:22} va={va:#010x} vsz={vsz:#x} raw={ro:#010x} rsz={rsz:#x}')
print('orig table ends at', hex(so + nsec * 40), 'detour end', hex(base + 16384))
after = so + nsec * 40
print('=== bytes after orig section table (64) ===', d[after:after + 64].hex(' '))
