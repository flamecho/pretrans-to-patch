"""Read-only installed Vita3K code inspection; never starts the application."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import sys, struct
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
B = Path(_ptp_config.value('input_ed27dbf299')).read_bytes()
PE = struct.unpack_from('<I', B, 60)[0]
N = struct.unpack_from('<H', B, PE + 6)[0]
O = struct.unpack_from('<H', B, PE + 20)[0]
BASE = struct.unpack_from('<Q', B, PE + 48)[0]
SECS = [struct.unpack_from('<8sIIIIIIHHI', B, PE + 24 + O + i * 40) for i in range(N)]

def at(va):
    rva = va - BASE
    s = next((s for s in SECS if s[2] <= rva < s[2] + s[3]))
    return s[4] + rva - s[2]

def addr(off):
    s = next((s for s in SECS if s[4] <= off < s[4] + s[3]))
    return BASE + s[2] + off - s[4]
md = Cs(CS_ARCH_X86, CS_MODE_64)
for lo, hi in zip(sys.argv[1::2], sys.argv[2::2]):
    lo, hi = (int(lo, 0), int(hi, 0))
    for i in md.disasm(B[lo:hi], addr(lo)):
        extra = ''
        if '[rip +' in i.op_str:
            off = int(i.op_str.split('[rip + ')[1].split(']')[0], 0)
            try:
                dest = at(i.address + i.size + off)
                s = B[dest:dest + 120].split(b'\x00')[0]
                if s and all((32 <= c < 127 for c in s)):
                    extra = ' ; ' + repr(s.decode())
            except StopIteration:
                pass
        if i.mnemonic == 'movabs' and i.op_str.startswith('rax,'):
            val = int(i.op_str.split(',')[1].strip(), 0)
            extra += ' ; ' + repr(val.to_bytes(8, 'little'))
        print(f'{i.address:012x} [{at(i.address):x}] {i.mnemonic} {i.op_str}{extra}')
