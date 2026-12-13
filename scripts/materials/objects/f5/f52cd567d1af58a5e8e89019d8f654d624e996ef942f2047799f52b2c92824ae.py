raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, math
EXE = _ptp_config.value('input_7786c79ca7')
d = open(EXE, 'rb').read()

def ent(b):
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values())) if n else 0
base = 2134016
seg = d[base:base + 16384]
mz = base + seg.find(b'MZ')
print('MZ at', hex(mz), 'rel', hex(mz - base))
elf = struct.unpack_from('<I', d, mz + 60)[0]
print('e_lfanew', hex(elf))
p = mz + elf
print('PE sig at', hex(p), d[p:p + 4])
nsec = struct.unpack_from('<H', d, p + 6)[0]
optsz = struct.unpack_from('<H', d, p + 20)[0]
magic = struct.unpack_from('<H', d, p + 24)[0]
chars, = struct.unpack_from('<H', d, p + 22)[0:1]
print('nsec', nsec, 'optsz', optsz, 'magic', hex(magic))
oh = p + 24
ep, = struct.unpack_from('<I', d, oh + 16)
ib, = struct.unpack_from('<I', d, oh + 28)
soi, = struct.unpack_from('<I', d, oh + 56)
print('EP', hex(ep), 'ImageBase', hex(ib), 'SizeOfImage', hex(soi))
dd = oh + (96 if magic == 267 else 112)
for i, nm in [(0, 'export'), (1, 'import'), (2, 'resource')]:
    rva, sz = struct.unpack_from('<II', d, dd + i * 8)
    print(f'  dir {nm} rva={rva:#x} size={sz}')
so = p + 24 + optsz
print('=== embedded sections ===')
for i in range(min(nsec, 12)):
    o = so + i * 40
    nm = d[o:o + 8]
    vsz, va, rsz, ro = struct.unpack_from('<IIII', d, o + 8)
    print(f'  {nm!r:20} va={va:#x} vsz={vsz:#x} raw={ro:#x} rsz={rsz:#x}')
print('table end', hex(so + nsec * 40), 'detour raw end', hex(base + 16384))
print('embedded module total size guess:', so + nsec * 40)
b = mz
try:
    iat_rva, iat_sz = struct.unpack_from('<II', d, dd + 1 * 8)
    if iat_rva and iat_rva < 16384:
        io = mz + iat_rva
        for k in range(20):
            oft, ts, fc, nm, ft = struct.unpack_from('<IIIII', d, io + k * 20)
            if nm == 0:
                break
            no = mz + nm
            s = d[no:no + 40].split(b'\x00')[0]
            print('  import DLL:', s)
except Exception as e:
    print('import parse err', e)
