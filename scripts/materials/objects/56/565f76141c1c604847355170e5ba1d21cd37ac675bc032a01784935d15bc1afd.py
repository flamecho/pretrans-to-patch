"""Strict title-local YOX opcode/typed-argument reader; no control-flow rewriting."""
from pathlib import Path
import collections
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN

def native_handler_table():
    data = (WORK / 'source/EBOOT.ELF').read_bytes()
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    registers = {'zero': 0}
    handlers = {}
    for ins in md.disasm(data[395232 + 160:396040 + 160], 395232):
        fields = ins.op_str.replace('$', '').replace(',', ' ').split()
        if ins.mnemonic == 'lui':
            registers[fields[0]] = int(fields[1], 0) << 16
        elif ins.mnemonic == 'addiu':
            value = registers.get(fields[1])
            registers[fields[0]] = None if value is None else value + int(fields[2], 0) & 4294967295
        elif ins.mnemonic == 'move':
            registers[fields[0]] = registers.get(fields[1])
        elif ins.mnemonic == 'sw':
            source, target = fields
            if target.endswith('(s2)'):
                offset = int(target.split('(')[0], 0)
                if 1404 <= offset < 1660 and offset % 4 == 0 and registers.get(source):
                    handlers[(offset - 1404) // 4] = registers[source]
    handlers[63] = 377800
    return handlers

def opcode_arities():
    data = (WORK / 'source/EBOOT.ELF').read_bytes()
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    primitives = {397928, 397992, 398008, 398052, 398156, 398240, 398304, 399760}
    counts = {}
    for op, address in native_handler_table().items():
        if address == 399528:
            counts[op] = 0
            continue
        calls = []
        for ins in md.disasm(data[address + 160:address + 160 + 1024], address):
            if ins.mnemonic == 'jal' and int(ins.op_str, 0) in primitives:
                calls.append(int(ins.op_str, 0))
            if ins.mnemonic == 'jr' and ins.op_str == '$ra':
                break
        counts[op] = len(calls)
    counts.update({1: 1, 2: 1, 3: 1, 4: 2, 5: 3, 6: 4, 7: 1, 15: 1, 16: 2, 17: 1, 18: 3, 19: 3, 20: 3, 21: 3, 22: 3, 23: 3, 24: 5, 25: 1, 26: 0, 27: 3, 28: 2, 30: 2, 32: 2, 33: 2, 34: 2, 35: 2, 36: 2, 37: 2, 38: 3, 39: 3, 40: 3, 41: 3, 48: 2, 49: 2, 50: 2, 51: 2, 52: 2, 53: 2, 58: 1, 59: 2, 60: 2, 63: 1})
    for op in range(64, 256):
        counts[op] = 0
    return counts

def read_script(data, arities=None):
    assert data[:4] == b'YOX\x00'
    version, code_size, pool_size = struct.unpack_from('<III', data, 4)
    assert version == 268435456
    assert 32 + code_size + pool_size == len(data)
    code = data[32:32 + code_size]
    pool = data[32 + code_size:]
    arities = arities or opcode_arities()
    instructions = []
    cursor = 0
    while cursor < len(code):
        start = cursor
        op = code[cursor]
        cursor += 1
        if op not in arities:
            raise ValueError(f'Unknown opcode {op:02x} at {start:x}')
        count = arities[op]
        args = []
        for _ in range(count):
            if cursor + 5 > len(code):
                raise ValueError(f'Argument overflow op={op:02x} at {start:x}')
            kind = code[cursor]
            value = struct.unpack_from('<I', code, cursor + 1)[0]
            if kind not in {1, 2, 4, 16, 32, 64}:
                raise ValueError(f'Bad argument kind {kind:02x}, op={op:02x}, at {start:x}, arg {cursor:x}')
            args.append({'kind': kind, 'value': value, 'value_code_offset': cursor + 1})
            cursor += 5
        if op == 1 and args[0]['value'] < 64:
            raise ValueError(f'Nested built-in invocation requires explicit handling at {start:x}')
        instructions.append({'offset': start, 'opcode': op, 'args': args, 'length': cursor - start})
    assert cursor == len(code)
    starts = {i['offset'] for i in instructions}
    string_refs = []
    for command in instructions:
        for argument in command['args']:
            if argument['kind'] in (4, 64):
                offset = argument['value']
                assert offset < len(pool), (command, len(pool))
                end = pool.index(0, offset)
                text = pool[offset:end].decode('cp932')
                string_refs.append({**argument, 'opcode': command['opcode'], 'command_offset': command['offset'], 'text': text, 'role': 'message' if command['opcode'] == 63 else 'typed_string'})
    return {'code_size': code_size, 'pool_size': pool_size, 'instructions': instructions, 'string_refs': string_refs}

def main():
    arities = opcode_arities()
    print('ARITIES', {hex(k): v for k, v in arities.items() if k < 64})
    reports = []
    failures = []
    for path in (WORK / 'source/image/SCRIPT').rglob('*.SCE'):
        data = path.read_bytes()
        if struct.unpack_from('<I', data, 4)[0] != 268435456:
            continue
        try:
            parsed = read_script(data, arities)
            reports.append({'path': path.relative_to(WORK).as_posix(), **parsed})
        except (AssertionError, ValueError, UnicodeDecodeError) as exc:
            failures.append({'path': path.relative_to(WORK).as_posix(), 'error': str(exc)})
    (WORK / 'yox_parsed.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'yox_parse_failures.json').write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PARSED', len(reports), 'FAIL', len(failures))
    print(*failures[:30], sep='\n')
if __name__ == '__main__':
    main()
