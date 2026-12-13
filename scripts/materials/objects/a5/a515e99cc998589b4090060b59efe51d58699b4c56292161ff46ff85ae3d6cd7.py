raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pefile, capstone, struct
FN = _ptp_config.value('input_2687c59180')
pe = pefile.PE(FN)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(FN, 'rb').read()

def off2va(off):
    for s in pe.sections:
        if s.PointerToRawData <= off < s.PointerToRawData + s.SizeOfRawData:
            return base + s.VirtualAddress + (off - s.PointerToRawData)
    return None
targets = {}
for kw in [b'2JEV~fC],)kv-L]Z', b'MalieScenario', b'ZLibIn_Full', b'LIBU', b'getLibSector']:
    i = data.find(kw)
    if i >= 0:
        targets[kw] = off2va(i)
print('=== raw search for 4-byte LE VA references ===')
for kw, va in targets.items():
    le = struct.pack('<I', va)
    poss = []
    s0 = 0
    while True:
        p = data.find(le, s0)
        if p < 0:
            break
        poss.append(p)
        s0 = p + 1
    print(f'  {kw.decode()!r:16} va={va:#x} refs={[hex(x) for x in poss]}')
text = [s for s in pe.sections if s.Name.startswith(b'.text')][0]
code = text.get_data()
cva = base + text.VirtualAddress
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
lines = []
last = None
for insn in md.disasm(code, cva):
    lines.append(f'{insn.address:#010x}  {insn.bytes.hex():<24} {insn.mnemonic:8} {insn.op_str}')
with open('maliesetup.asm', 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('disasm lines:', len(lines), '-> maliesetup.asm')
print('last disasm addr:', hex(int(lines[-1].split()[0], 16)))
print('=== .data strings ===')
ds = [s for s in pe.sections if s.Name.startswith(b'.data')][0]
dblob = ds.get_data()
import re
for m in re.finditer(b'[ -~]{5,}', dblob):
    vo = off2va(ds.PointerToRawData + m.start())
    print(f'  {vo:#x} {m.group().decode()!r}')
