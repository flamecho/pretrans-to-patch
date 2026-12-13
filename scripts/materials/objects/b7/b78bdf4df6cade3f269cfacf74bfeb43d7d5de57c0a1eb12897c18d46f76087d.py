raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, re, collections, math
FN = _ptp_config.value('input_cf4030ac7a')
d = open(FN, 'rb').read()
pe = pefile.PE(FN)
print('=== imports ===')
if hasattr(pe, 'DIRECTORY_ENTRY_IMPORT'):
    for m in pe.DIRECTORY_ENTRY_IMPORT:
        names = [i.name.decode() if i.name else f'ord{i.ordinal}' for i in m.imports]
        print(f'  {m.dll.decode():20s} n={len(names)}')
        print('     ', names[:40])
else:
    print('  (none)')
print('=== exports ===')
if hasattr(pe, 'DIRECTORY_ENTRY_EXPORT'):
    ex = pe.DIRECTORY_ENTRY_EXPORT
    print('  name:', ex.name)
    for e in ex.symbols[:20]:
        print('   ', e.ordinal, e.name, hex(e.address))
else:
    print('  (none)')

def ent(b):
    if not b:
        return 0
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values()))
prol = [b'U\x8b\xec', b'U\x89\xe5', b'SVW', b'VWU\x8b\xec', b'\x83\xec']
print('=== x86 pattern counts ===')
for p in prol:
    print(f'  {p.hex()} : {d.count(p)}')
print('=== MZ positions ===')
mzs = [m.start() for m in re.finditer(b'MZ', d)]
print('  MZ count', len(mzs), 'first', [hex(x) for x in mzs[:20]])
pes = [m.start() for m in re.finditer(b'PE\x00\x00', d)]
print('  PE count', len(pes), 'first', [hex(x) for x in pes[:20]])
secs = [(s.Name, s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData, s.Misc_VirtualSize) for s in pe.sections]
print('=== prologue distribution by section ===')
for name, va, ro, rsz, vsz in secs:
    blob = d[ro:ro + rsz]
    c = blob.count(b'U\x8b\xec') + blob.count(b'U\x89\xe5')
    print(f'  {name!r:20} raw={ro:#x} rsz={rsz:#x} prologues={c} ent={ent(blob):.2f}')

def rva2raw(r):
    for name, va, ro, rsz, vsz in secs:
        if va <= r < va + max(vsz, rsz):
            return ro + (r - va)
    return None
o = rva2raw(19533792)
print('ICON rva 0x12a0fe0 raw', hex(o), 'head:', d[o:o + 32].hex(' '), 'ent', round(ent(d[o:o + 1128]), 2))
