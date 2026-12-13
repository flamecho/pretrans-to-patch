"""Read-only inspection of the installed emulator's PE strings and xrefs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import re
import struct
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from capstone.x86 import X86_OP_MEM, X86_REG_RIP
data = Path(_ptp_config.value('input_085ba611bc')).read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
n = struct.unpack_from('<H', data, pe + 6)[0]
opt = struct.unpack_from('<H', data, pe + 20)[0]
base = struct.unpack_from('<Q', data, pe + 48)[0]
sections = [struct.unpack_from('<8sIIIIIIHHI', data, pe + 24 + opt + 40 * i) for i in range(n)]

def addr(off):
    s = next((s for s in sections if s[4] <= off < s[4] + s[3]))
    return base + s[2] + off - s[4]
strings = {}
pattern = sys.argv[1] if len(sys.argv) > 1 else '(?i)(load_self|self.*(header|segment|decrypt|load)|(?:invalid|failed|error|unsupported).*(SELF|segment|ELF)|compressed.*segment|scePvfOpenUserFile|inflate.*fail)'
for m in re.finditer(b'[\\x20-\\x7e]{5,}\\x00', data):
    text = m.group()[:-1].decode('ascii')
    if re.search(pattern, text):
        try:
            va = addr(m.start())
        except StopIteration:
            continue
        strings[va] = text
        print(f'STR [{m.start():x}] {va:x}: {text}')
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True
for s in sections:
    if not s[-1] & 536870912:
        continue
    code = data[s[4]:s[4] + s[3]]
    for match in re.finditer(b'[\\x48\\x4c][\\x8b\\x8d][\\x05\\x0d\\x15\\x1d\\x25\\x2d\\x35\\x3d]....', code, re.DOTALL):
        offset = match.start()
        candidate = code[offset:offset + 7]
        target = base + s[2] + offset + 7 + struct.unpack_from('<i', candidate, 3)[0]
        if target not in strings:
            continue
        ins = next(md.disasm(candidate, base + s[2] + offset))
        for op in ins.operands:
            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                target = ins.address + ins.size + op.mem.disp
                if target in strings:
                    off = s[4] + ins.address - base - s[2]
                    print(f'XREF [{off:x}] {ins.address:x} -> {strings[target]}')
