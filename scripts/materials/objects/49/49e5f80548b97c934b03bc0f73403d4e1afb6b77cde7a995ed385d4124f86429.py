raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone
FN = _ptp_config.value('input_baa65a3f21')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(FN, 'rb').read()

def va2off(va):
    for s in pe.sections:
        if s.VirtualAddress + base <= va < s.VirtualAddress + base + s.SizeOfRawData:
            return s.PointerToRawData + (va - base - s.VirtualAddress)
    return None
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.detail = True

def disasm_range(start_va, length):
    off = va2off(start_va)
    code = data[off:off + length]
    print(f'==== {start_va:#x} (+{length:#x}) ====')
    for insn in md.disasm(code, start_va):
        print(f'{insn.address:#010x}  {insn.bytes.hex():<22} {insn.mnemonic:8} {insn.op_str}')
disasm_range(268457728, 608)
print()
disasm_range(268464768, 672)
