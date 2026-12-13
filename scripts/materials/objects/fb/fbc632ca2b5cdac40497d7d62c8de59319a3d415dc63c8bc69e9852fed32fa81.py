"""Read-only address-aware dump of this title's first ELF LOAD segment."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
work = Path(__file__).resolve().parent
data = (work / 'EBOOT.analysis.elf').read_bytes()
decoder = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
for span in sys.argv[1:]:
    begin, end = [int(value, 16) for value in span.split(':')]
    assert 0 <= begin < end <= 2972408
    for instruction in decoder.disasm(data[begin + 192:end + 192], begin):
        print(f'{instruction.address:08x} {instruction.mnemonic:10} {instruction.op_str}')
