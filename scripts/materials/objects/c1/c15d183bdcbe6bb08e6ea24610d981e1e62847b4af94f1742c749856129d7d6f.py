raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone, struct
FN = _ptp_config.value('input_1ebda37636')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(FN, 'rb').read()
print('base', hex(base), 'size', len(data))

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
KW = [b'2JEV~fC],)kv-L]Z', b'MalieScenario', b'ZLibIn_Full', b'LIBU', b'getLibSector', b'ZLibOut', b'Malie']
tgt = {}
for kw in KW:
    i = data.find(kw)
    if i >= 0:
        va = off2va(i)
        tgt[kw] = va
        print(f'{kw!r:24} fileoff={i:#x} va={va:#x}')
    else:
        print(f'{kw!r:24} NOT FOUND')
refs = {v: k for k, v in tgt.items() if v}
text = [s for s in pe.sections if s.Name.startswith(b'.text')][0]
code = text.get_data()
cva = base + text.VirtualAddress
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.detail = True
insns = list(md.disasm(code, cva))
print('total insns', len(insns))
hits = []
for idx, insn in enumerate(insns):
    b = insn.bytes
    for tva, kw in refs.items():
        le = struct.pack('<I', tva)
        if le in b:
            hits.append((insn.address, kw, insn.mnemonic, insn.op_str, idx))
            break
print('=== xref sites ===')
for addr, kw, mn, ops, idx in hits:
    print(f'  @{addr:#010x} {kw.decode()!r:16} {mn} {ops}')
    for j in range(max(0, idx - 14), min(len(insns), idx + 6)):
        p = insns[j]
        mark = '>>' if j == idx else '  '
        print(f'      {mark} {p.address:#010x} {p.mnemonic:8} {p.op_str}')
    print()
