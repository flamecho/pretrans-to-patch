"""Record original native font resource references and their instruction context."""
from pathlib import Path
import sys
import struct
import re
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from a64_refs import refs

def main():
    flat = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    text_size = struct.unpack_from('<I', nso, 24)[0]
    references = refs(flat, text_size)
    disassembler = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    output = []
    for needle in ('FONT_', 'info', 'ゴシック', 'font_switch', '明朝', 'モダン'):
        for match in re.finditer(re.escape(needle.encode('utf-8')), flat):
            position = match.start()
            start = flat.rfind(b'\x00', max(position - 120, 0), position) + 1
            stop = flat.find(b'\x00', position)
            uses = [address for address, target in references.items() if start <= target <= position]
            output.append(f'\n{needle}: {position:#x} start={start:#x} {flat[start:stop]!r} refs={[hex(u) for u in uses]}')
            for address in uses:
                for instruction in disassembler.disasm(flat[address - 40:address + 160], address - 40):
                    output.append(f'{instruction.address:08x}  {instruction.mnemonic:9s} {instruction.op_str}')
    (WORK / 'font_consumer_refs.txt').write_text('\n'.join(output), encoding='utf-8')
    print('\n'.join(output[:280]))
if __name__ == '__main__':
    main()
