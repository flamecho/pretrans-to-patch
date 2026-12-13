raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, math, collections, re, sys
EXE = _ptp_config.value('input_bdf99feed7')
d = open(EXE, 'rb').read()
print('exe size', len(d), hex(len(d)))

def ent(b):
    if not b:
        return 0
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values()))
pe = struct.unpack_from('<I', d, 60)[0]
print('PE', hex(pe), d[pe:pe + 4])
nsec = struct.unpack_from('<H', d, pe + 6)[0]
optsz = struct.unpack_from('<H', d, pe + 20)[0]
magic = struct.unpack_from('<H', d, pe + 24)[0]
print('nsec', nsec, 'optsz', optsz, 'magic', hex(magic))
dd = pe + 24 + (96 if magic == 267 else 112)
names = ['export', 'import', 'resource', 'exception', 'security', 'basereloc', 'debug', 'arch', 'globalptr', 'tls', 'loadcfg', 'boundimport', 'iat', 'delayimport', 'clr', 'res']
print('--- data directories ---')
for i in range(16):
    rva, sz = struct.unpack_from('<II', d, dd + i * 8)
    if rva or sz:
        print(f'   [{i}] {names[i]:12s} rva={rva:#010x} size={sz}')
secs = []
so = pe + 24 + optsz
print('--- sections ---')
for i in range(nsec):
    o = so + i * 40
    name = d[o:o + 8]
    vsz, va, rsz, ro = struct.unpack_from('<IIII', d, o + 8)
    chars, = struct.unpack_from('<I', d, o + 36)
    secs.append((name, va, vsz, ro, rsz, chars))
    print(f'   sec[{i}] name={name!r} va={va:#010x} vsz={vsz:#x} raw={ro:#010x} rsz={rsz:#x} chars={chars:#010x} ent={ent(d[ro:ro + rsz]):.2f}')

def rva2raw(r):
    for name, va, vsz, ro, rsz, ch in secs:
        if va <= r < va + max(vsz, rsz):
            return ro + (r - va)
    return None
res_rva, res_sz = struct.unpack_from('<II', d, dd + 2 * 8)
print('resource dir rva', hex(res_rva), 'size', res_sz)
rr = rva2raw(res_rva)
print('resource raw', hex(rr) if rr is not None else None)
TYPES = {1: 'CURSOR', 2: 'BITMAP', 3: 'ICON', 4: 'MENU', 5: 'DIALOG', 6: 'STRING', 7: 'FONTDIR', 8: 'FONT', 9: 'ACCEL', 10: 'RCDATA', 11: 'MSGTABLE', 12: 'GRPCURSOR', 14: 'GRPICON', 16: 'VERSION', 24: 'MANIFEST'}
leaves = []

def walk(off, dep=0, labs=[]):
    nn, ni = struct.unpack_from('<HH', d, rr + off + 12)
    for k in range(nn + ni):
        eo = rr + off + 16 + k * 8
        name, sub = struct.unpack_from('<II', d, eo)
        if name & 2147483648:
            no = rr + (name & 2147483647)
            ln, = struct.unpack_from('<H', d, no)
            nm = d[no + 2:no + 2 + ln * 2].decode('utf-16-le', 'replace')
        else:
            nm = name
        if dep == 0 and isinstance(nm, int):
            nm = TYPES.get(nm, f'type{nm}')
        if sub & 2147483648:
            walk(sub & 2147483647, dep + 1, labs + [str(nm)])
        else:
            drva, sz = struct.unpack_from('<II', d, rr + sub)
            raw = rva2raw(drva)
            leaves.append((labs + [str(nm)], drva, raw, sz))
            print(f"   LEAF {'/'.join(labs + [str(nm)])} rva={drva:#x} raw={raw:#x} size={sz:,}")
print('--- resource leaves ---')
walk(0)
leaves.sort(key=lambda x: -x[3])
big = leaves[0]
labs, drva, raw, sz = big
print('=== biggest resource:', '/'.join(labs), 'raw', hex(raw), 'size', sz, '===')
b = d[raw:raw + sz]
print('entropy', round(ent(b), 3))
print('head 256:', b[:256].hex(' '))
print('head ascii:', re.findall(b'[ -~]{4,}', b[:512]))
print('tail 64:', b[-64:].hex(' '))
for sig, nm in [(b'x\x9c', 'zlib9c'), (b'x\x01', 'zlib01'), (b'x\xda', 'zlibda'), (b'x^', 'zlib5e'), (b'\x1f\x8b', 'gzip'), (b']\x00\x00', 'lzma5d'), (b'(\xb5/\xfd', 'zstd'), (b'\x04"M\x18', 'lz4'), (b'BZh', 'bz2'), (b'MZ', 'MZ'), (b'PK\x03\x04', 'zip'), (b'LIBP', 'LIBP')]:
    c = b.count(sig)
    if c:
        print(f'   sig {nm}: {c} @ {hex(b.find(sig))}')
print('   g_index u16:', b.count('g_index'.encode('utf-16-le')))
print('   0x80000012:', b.count(struct.pack('<I', 2147483666)))
print('=== whole-exe zlib/gzip signature scan ===')
for sig, nm in [(b'x\x9c', 'zlib9c'), (b'x\x01', 'zlib01'), (b'x\xda', 'zlibda'), (b'\x1f\x8b', 'gzip')]:
    pos = []
    s0 = 0
    while True:
        p = d.find(sig, s0)
        if p < 0:
            break
        pos.append(p)
        s0 = p + 1
        if len(pos) >= 8:
            break
    print(f'   {nm}: {pos}')
