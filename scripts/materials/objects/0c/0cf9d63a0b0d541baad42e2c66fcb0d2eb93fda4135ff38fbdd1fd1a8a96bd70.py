"""Read-only probes for the original GHP executable, scripts and databases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import argparse
import json
from pathlib import Path
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from ghp_stcm_rewrite import layout, u
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_e8e709d021')

def raw_commands(blob):
    export = u(blob, 32)
    pos = blob.index(b'CODE_START_') + 16
    commands = {}
    while pos < export - 8:
        op, count, size = struct.unpack_from('<3I', blob, pos)
        assert size % 4 == 0 and size >= 12 + count * 12 and (pos + size <= export - 8)
        commands[pos] = (op, count, size)
        pos += size
    assert pos == export - 8
    return commands

def literals(blob):
    commands = raw_commands(blob)
    found = []
    for start, (op, count, size) in commands.items():
        for field in range(start + 12, start + 12 + 12 * count, 12):
            ptr = u(blob, field)
            if not start + 12 + 12 * count <= ptr <= start + size - 16:
                continue
            kind, words, active, length = struct.unpack_from('<4I', blob, ptr)
            if kind != 0 or active != 1 or (not length) or (length != words * 4):
                continue
            if ptr + 16 + length > start + size:
                continue
            raw = blob[ptr + 16:ptr + 16 + length]
            if 0 not in raw or any(raw[raw.index(0):]):
                continue
            try:
                text = raw.split(b'\x00', 1)[0].decode('utf-8')
            except UnicodeError:
                continue
            found.append(dict(command=start, op=op, field=ptr, pos=ptr + 16, text=text))
    return found

def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('asm', 'calls', 'refs', 'find', 'inventory', 'script'))
    p.add_argument('values', nargs='*')
    a = p.parse_args()
    blob = (WORK / 'main.flat').read_bytes()
    text_size = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.skipdata = True
    if a.mode == 'asm':
        start, end = [int(v, 0) for v in a.values]
        for ins in md.disasm(blob[start:end], start):
            print(f'{ins.address:07x} {ins.mnemonic} {ins.op_str}')
    elif a.mode == 'calls':
        targets = {int(v, 0) for v in a.values}
        for off in range(0, text_size, 4):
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
        for ins in md.disasm(blob[:text_size], 0):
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
                        if 0 < pointer < len(blob):
                            regs[args[0]] = (pointer, ins.address)
                        else:
                            regs.pop(args[0], None)
                    elif ins.mnemonic.startswith('ld'):
                        regs.pop(args[0], None)
            elif args and args[0] in regs and (ins.mnemonic not in ('str', 'stp', 'cmp', 'tst', 'cbz', 'cbnz')):
                regs.pop(args[0], None)
    elif a.mode == 'find':
        for term in a.values:
            for encoding in ('utf-8', 'cp932'):
                try:
                    needle = term.encode(encoding)
                except UnicodeError:
                    continue
                for hit in re.finditer(re.escape(needle), blob):
                    print(term, encoding, hex(hit.start()), repr(blob[max(0, hit.start() - 32):hit.start() + len(needle) + 64]))
    elif a.mode == 'script':
        data = (WORK / 'scripts' / a.values[0]).read_bytes()
        start, end = [int(v, 0) for v in a.values[1:]]
        commands = raw_commands(data)
        lit = defaultdict(list)
        for row in literals(data):
            lit[row['command']].append(row['text'])
        for at, (op, n, size) in commands.items():
            if start <= at < end:
                args = [struct.unpack_from('<3I', data, at + 12 + 12 * j) for j in range(n)]
                print(hex(at), hex(op), args, lit[at])
    else:
        counts = Counter()
        examples = defaultdict(list)
        names = Counter()
        inventory = []
        for path in (WORK / 'scripts').rglob('*.DAT'):
            rel = path.relative_to(WORK / 'scripts').as_posix()
            for row in literals(path.read_bytes()):
                if not row['text'] or any((ord(c) < 32 for c in row['text'])):
                    continue
                inventory.append(dict(file=rel, **row))
                counts[row['op']] += 1
                if len(examples[row['op']]) < 12:
                    examples[row['op']].append((rel, hex(row['command']), row['text']))
                if row['op'] in (60040, 60264):
                    names[row['text']] += 1
        (WORK / 'repair_literal_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False) + '\n', encoding='utf-8')
        print('COUNTS')
        for k, v in counts.most_common():
            if k < 4096 or k in (58252, 58476, 60040, 60264):
                print(hex(k), v, examples[k])
        print('NAMES', json.dumps(names, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
