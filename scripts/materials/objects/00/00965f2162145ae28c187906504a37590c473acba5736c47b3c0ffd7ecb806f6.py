raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone, struct
FN = _ptp_config.value('input_b88c1095c1')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
d = open(FN, 'rb').read()
print('base', hex(base), 'size', len(d))
for s in pe.sections:
    print('  sec', s.Name.rstrip(b'\x00'), hex(s.VirtualAddress), 'vsz', hex(s.Misc_VirtualSize), 'raw', hex(s.PointerToRawData), 'rsz', hex(s.SizeOfRawData))

def off2va(off):
    for s in pe.sections:
        if s.PointerToRawData <= off < s.PointerToRawData + s.SizeOfRawData:
            return base + s.VirtualAddress + (off - s.PointerToRawData)
    return None

def va2off(va):
    for s in pe.sections:
        if s.VirtualAddress + base <= va < s.VirtualAddress + base + s.SizeOfRawData:
            return s.PointerToRawData + (va - base - s.VirtualAddress)
    return None
tgt = {}
for kw in [b'MalieScenario', b'ZLibIn_Full', b'2JEV~fC],)kv-L]Z', b'LIBU', b'maliesetup', b'malie.ini']:
    i = d.find(kw)
    if i >= 0:
        tgt[kw] = off2va(i)
        print(f'{kw!r:22} fileoff={i:#x} va={tgt[kw]:#x}')
iat = {}
for m in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
    for imp in m.imports:
        if imp.name:
            iat[imp.address] = imp.name.decode()
print('=== refs ===')
for kw, va in tgt.items():
    le = struct.pack('<I', va)
    pos = []
    s0 = 0
    while True:
        p = d.find(le, s0)
        if p < 0:
            break
        pos.append(p)
        s0 = p + 1
    print(f'  {kw.decode()!r}: {[hex(x) for x in pos]}')
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.detail = True

def show_around(addr, before=40, after=10):
    off = va2off(addr)
    if off is None:
        print('no off', hex(addr))
        return
    start = addr - 288
    o = va2off(start)
    if o is None:
        start = addr
        o = off
    blob = d[o:o + (addr - start) + 256]
    insns = list(md.disasm(blob, start))
    for insn in insns:
        note = ''
        import re
        mm = re.search('\\[0x([0-9a-f]+)\\]', insn.op_str)
        if mm:
            v = int(mm.group(1), 16)
            if v in iat:
                note = f'  ; {iat[v]}'
        mark = '>>' if insn.address == addr else '  '
        print(f'  {mark}{insn.address:#010x}  {insn.mnemonic:8} {insn.op_str}{note}')
for kw, va in tgt.items():
    le = struct.pack('<I', va)
    p = d.find(le)
    if p < 0:
        continue
    xr = off2va(p)
    print(f'\n===== xref to {kw.decode()!r} at {xr:#x} =====')
    show_around(xr)
PY_MARK = None
