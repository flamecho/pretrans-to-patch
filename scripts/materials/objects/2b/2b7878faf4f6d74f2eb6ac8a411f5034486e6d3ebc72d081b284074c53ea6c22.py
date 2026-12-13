"""Focused read-only disassembly and resource probes for BWS."""
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from pathlib import Path
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_0414b33ff0')
NATIVE = WORK / 'main.flat'

def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('asm', 'calls', 'refs', 'find', 'floats'))
    p.add_argument('values', nargs='+')
    a = p.parse_args()
    blob = NATIVE.read_bytes()
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.skipdata = True
    if a.mode == 'asm':
        start, end = [int(v, 0) for v in a.values]
        for ins in md.disasm(blob[start:end], start):
            print(f'{ins.address:07x} {ins.mnemonic} {ins.op_str}')
    elif a.mode == 'calls':
        targets = {int(v, 0) for v in a.values}
        for off in range(0, 2600960, 4):
            word, = struct.unpack_from('<I', blob, off)
            if word >> 26 in (5, 37):
                rel = word & 67108863
                if rel & 33554432:
                    rel -= 67108864
                target = off + rel * 4
                if target in targets:
                    print(hex(off), 'bl' if word >> 26 == 37 else 'b', hex(target))
    elif a.mode == 'refs':
        targets = {int(v, 0) for v in a.values}
        regs = {}
        for ins in md.disasm(blob[:2600960], 0):
            args = ins.op_str.split(', ')
            if ins.mnemonic in ('adrp', 'adr'):
                regs[args[0]] = (int(args[1].removeprefix('#'), 0), ins.address)
                if regs[args[0]][0] in targets:
                    print(hex(ins.address), ins.mnemonic, ins.op_str)
            elif ins.mnemonic == 'add' and len(args) == 3 and (args[1] in regs) and args[2].startswith('#'):
                target, origin = regs[args[1]]
                value = target + int(args[2][1:], 0)
                if value in targets:
                    print(hex(ins.address), hex(origin), hex(value), ins.op_str)
                regs[args[0]] = (value, ins.address)
            elif ins.mnemonic.startswith(('ld', 'st')) and len(args) >= 2:
                match = re.search('\\[(x\\d+)(?:, #(0x[0-9a-f]+|\\d+))?\\]', ins.op_str)
                if match and match[1] in regs:
                    value = regs[match[1]][0] + int(match[2] or '0', 0)
                    if value in targets:
                        print(hex(ins.address), hex(value), ins.mnemonic, ins.op_str)
                    if ins.mnemonic == 'ldr' and args[0].startswith('x') and (0 <= value < len(blob) - 8):
                        pointer, = struct.unpack_from('<Q', blob, value)
                        if 0 < pointer < 33554432:
                            regs[args[0]] = (pointer, ins.address)
                        else:
                            regs.pop(args[0], None)
                    elif ins.mnemonic.startswith('ld'):
                        regs.pop(args[0], None)
            elif args and args[0] in regs and (ins.mnemonic not in ('str', 'stp', 'cmp', 'tst', 'cbz', 'cbnz')):
                regs.pop(args[0], None)
    elif a.mode == 'find':
        for value in a.values:
            for encoding in ('utf-8', 'cp932', 'utf-16-le'):
                try:
                    needle = value.encode(encoding)
                except UnicodeError:
                    continue
                for path in [NATIVE, *WORK.joinpath('scripts').rglob('*.DAT'), *WORK.joinpath('display_source').rglob('*')]:
                    if not path.is_file():
                        continue
                    raw = path.read_bytes()
                    for hit in re.finditer(re.escape(needle), raw):
                        at = hit.start()
                        print(str(path.relative_to(WORK)), encoding, hex(at), repr(raw[max(0, at - 24):at + len(needle) + 24]))
    elif a.mode == 'floats':
        for value in a.values:
            needle = struct.pack('<f', float(value))
            print(value, [hex(m.start()) for m in re.finditer(re.escape(needle), blob) if m.start() % 4 == 0])
if __name__ == '__main__':
    main()
