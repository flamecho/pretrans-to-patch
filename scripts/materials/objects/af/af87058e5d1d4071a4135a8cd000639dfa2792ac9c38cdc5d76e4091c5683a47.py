"""Read-only ARM64 inspection of the original verified main image."""
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
if __name__ == '__main__':
    flat = (WORK / 'main.flat').read_bytes()
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for value in sys.argv[1:]:
        left, right = [int(item, 16) for item in value.split(':')]
        for instruction in decoder.disasm(flat[left:right], left):
            print(f'{instruction.address:08x}  {instruction.mnemonic:9s} {instruction.op_str}')
