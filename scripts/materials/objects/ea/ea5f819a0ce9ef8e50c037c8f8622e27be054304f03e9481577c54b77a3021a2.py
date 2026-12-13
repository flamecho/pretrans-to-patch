raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone
FN = _ptp_config.value('input_77b2decff2')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(FN, 'rb').read()

def va2off(va):
    for s in pe.sections:
        if s.VirtualAddress + base <= va < s.VirtualAddress + base + s.SizeOfRawData:
            return s.PointerToRawData + (va - base - s.VirtualAddress)
    return None
iat = {}
for m in getattr(pe, 'DIRECTORY_ENTRY_IMPORT', []):
    for imp in m.imports:
        if imp.name:
            iat[imp.address] = imp.name.decode()
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)

def disasm_skip(start, end):
    off = va2off(start)
    blob = data[off:off + (end - start)]
    out = []
    a = start
    while a < end:
        got = False
        for insn in md.disasm(blob[a - start:a - start + 16], a):
            note = ''
            if '[' in insn.op_str:
                import re
                mm = re.search('0x([0-9a-f]+)', insn.op_str)
                if mm:
                    v = int(mm.group(1), 16)
                    if v in iat:
                        note = f'  ; {iat[v]}'
            out.append(f'{insn.address:#010x}  {insn.bytes.hex():<20} {insn.mnemonic:8} {insn.op_str}{note}')
            a = insn.address + insn.size
            got = True
            break
        if not got:
            out.append(f'{a:#010x}  ??')
            a += 1
    return out
lines = disasm_skip(268457472, 268468224)
open('dll_dis.txt', 'w', encoding='utf-8').write('\n'.join(lines))
print('lines', len(lines))

def show(lo, hi):
    print(f'===== {lo:#x}..{hi:#x} =====')
    for l in lines:
        a = int(l.split()[0], 16)
        if lo <= a < hi:
            print(l)
show(268464624, 268464928)
