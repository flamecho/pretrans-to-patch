raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone, struct, collections, math
FN = _ptp_config.value('input_1ec43ea011')
d = open(FN, 'rb').read()
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
oh = pe.OPTIONAL_HEADER
print('ImageBase', hex(base), 'EntryPoint rva', hex(oh.AddressOfEntryPoint), 'SizeOfImage', hex(oh.SizeOfImage), 'SizeOfHeaders', hex(oh.SizeOfHeaders))

def ent(b):
    if not b:
        return 0
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values()))

def rva2raw(r):
    for s in pe.sections:
        if s.VirtualAddress <= r < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (r - s.VirtualAddress)
    return None
ep = oh.AddressOfEntryPoint
print('EP fileoff', hex(rva2raw(ep)))
print('=== .text head 128 ===')
txt = [s for s in pe.sections if s.Name.startswith(b'.text')][0]
print(d[txt.PointerToRawData:txt.PointerToRawData + 128].hex(' '))
print('=== EP bytes (fileoff) ===')
o = rva2raw(ep)
print(d[o:o + 64].hex(' '))
print('=== .detour ===')
det = [s for s in pe.sections if s.Name.startswith(b'.detour')][0]
blob = d[det.PointerToRawData:det.PointerToRawData + det.SizeOfRawData]
print('ent', round(ent(blob), 3), 'nonzero', sum((1 for b in blob if b)))
nz0 = next((i for i, b in enumerate(blob) if b), None)
print('first nonzero at', hex(nz0) if nz0 is not None else None)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
print('--- disasm .detour from +0 (fileoff start) ---')
cnt = 0
for insn in md.disasm(blob[:1536], base + det.VirtualAddress):
    print(f'{insn.address:#010x}  {insn.bytes.hex():<20} {insn.mnemonic:8} {insn.op_str}')
    cnt += 1
    if cnt > 60:
        break
print('--- ascii strings in .detour ---')
import re
for m in re.finditer(b'[ -~]{4,}', blob):
    print('  ', m.group())
print('=== .data9 head/tail ===')
d9 = [s for s in pe.sections if b'data\x009' in s.Name][0]
b9 = d[d9.PointerToRawData:d9.PointerToRawData + d9.SizeOfRawData]
print('size', len(b9), 'ent', round(ent(b9), 3))
print('head 64:', b9[:64].hex(' '))
print('tail 64:', b9[-64:].hex(' '))
