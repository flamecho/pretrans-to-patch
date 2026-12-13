"""Bounded native disassembly for same-title literals and typography consumers."""
from bisect import bisect_right
from collections import defaultdict
import json
from pathlib import Path
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
WORK = Path(__file__).resolve().parents[1]

def main():
    script = json.loads((WORK / 'native/dump/script.json').read_text(encoding='utf-8'))
    image = (WORK / 'native/main.memory.bin').read_bytes()
    methods = {int(row['Address']): row for row in script['ScriptMethod']}
    addresses = sorted(set((int(a) for a in script['Addresses'])))
    literals = {int(row['Address']): row['Value'] for row in script['ScriptString']}
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    refs = []
    selected = []
    for start, method in sorted(methods.items()):
        name = method['Name']
        if not any((token in name for token in ('ADVManager$$', 'ADVManager.<', 'NameInput', 'Garden', 'FileManager$$', 'Quiz', 'Music', 'Song', 'Replay', 'EndCredit', 'CharacterName', 'MaruConeMaster', 'Dictionary', 'Mythology', 'TitleManager', 'GameManager', 'SystemData', 'ClearData'))):
            continue
        pos = bisect_right(addresses, start)
        end = min(addresses[pos] if pos < len(addresses) else start + 65536, len(image))
        if start >= end:
            continue
        regs = {}
        hits, calls, listing = ([], [], [])
        for address, size, mnemonic, operands in decoder.disasm_lite(image[start:end], start):
            listing.append(f'{address:08X}  {mnemonic:7} {operands}')
            parts = [p.strip() for p in operands.split(',')]
            if mnemonic == 'adrp' and len(parts) == 2:
                regs[parts[0]] = int(parts[1].lstrip('#'), 0)
            elif mnemonic == 'add' and len(parts) == 3 and (parts[1] in regs) and parts[2].startswith('#'):
                regs[parts[0]] = regs[parts[1]] + int(parts[2][1:], 0)
                if regs[parts[0]] in literals:
                    hits.append({'at': address, 'slot': regs[parts[0]], 'text': literals[regs[parts[0]]]})
            elif mnemonic == 'mov' and len(parts) == 2 and (parts[1] in regs):
                regs[parts[0]] = regs[parts[1]]
            elif mnemonic.startswith('ldr'):
                match = re.search('\\[(x\\d+)(?:, #([^\\]]+))?\\]', operands)
                if match and match[1] in regs:
                    slot = regs[match[1]] + (int(match[2], 0) if match[2] else 0)
                    if slot in literals:
                        hits.append({'at': address, 'slot': slot, 'text': literals[slot]})
                    if mnemonic == 'ldr' and parts[0].startswith('x') and (0 <= slot <= len(image) - 8):
                        regs[parts[0]] = struct.unpack_from('<Q', image, slot)[0]
                    else:
                        regs.pop(parts[0], None)
                else:
                    regs.pop(parts[0], None)
            elif mnemonic in ('bl', 'b') and operands.startswith('#'):
                dest = int(operands[1:], 0)
                target = methods.get(dest, {}).get('Name', f'{dest:X}')
                calls.append({'at': address, 'destination': dest, 'method': target})
                if mnemonic == 'bl':
                    for i in range(19):
                        regs.pop(f'x{i}', None)
            elif parts and parts[0].startswith(('x', 'w')) and (mnemonic not in ('str', 'stp', 'cmp', 'tst')):
                regs.pop(parts[0], None)
        font_calls = [c for c in calls if any((t in c['method'] for t in ('font', 'Font', 'set_text', 'set_enableWord', 'set_lineSpacing', 'set_characterSpacing')))]
        refs.append({'name': name, 'start': start, 'end': end, 'literals': hits, 'font_and_text_calls': font_calls})
        if font_calls and name.startswith('ADVManager$$') or name in ('ADVManager$$.cctor', 'ADVManager$$.ctor', 'NameInput$$NameInit', 'NameInput$$Start'):
            selected.append(f'\n{name} {start:08X}-{end:08X}\n' + '\n'.join(listing))
    (WORK / 'reports/native_consumer_refs.json').write_text(json.dumps(refs, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'native/selected_consumers.asm.txt').write_text('\n'.join(selected), encoding='utf-8')
    print(json.dumps({'methods': len(refs), 'methods_with_literal_refs': sum((bool(r['literals']) for r in refs)), 'font_disassemblies': len(selected)}, indent=2))
if __name__ == '__main__':
    main()
