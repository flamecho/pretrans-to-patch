raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone
FN = _ptp_config.value('input_81f837387b')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(FN, 'rb').read()

def va2off(va):
    for s in pe.sections:
        if s.VirtualAddress + base <= va < s.VirtualAddress + base + s.SizeOfRawData:
            return s.PointerToRawData + (va - base - s.VirtualAddress)
    return None

def cstr(va):
    o = va2off(va)
    if o is None:
        return None
    e = data.find(b'\x00', o)
    return data[o:e]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)

def dis(start, length):
    off = va2off(start)
    code = data[off:off + length]
    print(f'==== {start:#x} ====')
    for insn in md.disasm(code, start):
        print(f'{insn.address:#010x}  {insn.bytes.hex():<22} {insn.mnemonic:8} {insn.op_str}')
print('string @0x1001282c:', cstr(268511276))
print('string @0x100133ac:', cstr(268514220))
print()
dis(268464640, 832)
print()
dis(268466800, 448)
