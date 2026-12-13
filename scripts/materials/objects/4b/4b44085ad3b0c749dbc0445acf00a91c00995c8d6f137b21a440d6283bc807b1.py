"""Read-only native literal/xref index, not a proof of reachability."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_1402292c21'))
from revision_common import *
import re
import struct
from collections import defaultdict
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from capstone.arm import ARM_OP_IMM, ARM_OP_REG, ARM_OP_MEM
flat = (WORK / 'main.flat').read_bytes()
nso = (WORK / 'exefs/main').read_bytes()
segments = [struct.unpack_from('<III', nso, offset) for offset in (16, 32, 48)]
text_size = segments[0][2]
ro_start, ro_size = segments[1][1:]
assert not (WORK / 'exefs/main.npdm').read_bytes()[12] & 1, 'Expected ARM32 from NPDM'
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = True
md.skipdata = True
code = list(md.disasm(flat[:text_size], 0))
registers = {}
refs = defaultdict(list)
for instruction in code:
    op = instruction.mnemonic
    operands = instruction.operands if instruction.id else []
    registers['pc'] = instruction.address + 8
    result = None
    destination = instruction.reg_name(operands[0].reg) if operands and operands[0].type == ARM_OP_REG else None

    def value(operand):
        if operand.type == ARM_OP_IMM:
            return operand.imm
        if operand.type == ARM_OP_REG:
            return registers.get(instruction.reg_name(operand.reg))
        return None
    if op == 'mov' and len(operands) == 2:
        result = value(operands[1])
    elif op in ('add', 'sub') and len(operands) == 3:
        a, b = (value(operands[1]), value(operands[2]))
        if a is not None and b is not None:
            result = (a + b if op == 'add' else a - b) & 4294967295
    elif op == 'ldr' and len(operands) == 2 and (operands[1].type == ARM_OP_MEM):
        mem = operands[1].mem
        base = registers.get(instruction.reg_name(mem.base))
        index = registers.get(instruction.reg_name(mem.index), 0) if mem.index else 0
        if base is not None and index is not None:
            address = base + mem.disp + index
            if 0 <= address <= len(flat) - 4:
                result = struct.unpack_from('<I', flat, address)[0]
    if destination and op in ('ldr', 'mov', 'add', 'sub'):
        registers.pop(destination, None)
        if result is not None:
            registers[destination] = result
            if ro_start <= result < ro_start + ro_size:
                refs[result].append(instruction.address)
    if op in ('b', 'bx') or (op == 'pop' and 'pc' in instruction.op_str):
        registers.clear()
strings = []
position = ro_start
while position < ro_start + ro_size:
    end = flat.find(b'\x00', position, ro_start + ro_size)
    if end < 0:
        break
    raw = flat[position:end]
    try:
        value = raw.decode('utf-8')
    except UnicodeDecodeError:
        value = ''
    if value and (re.search('[ぁ-ヿ一-鿿]', value) or any((t in value for t in ('FONT', 'KERNING', 'MSG', 'ENTRY', 'ITEM_LIST', 'QT_LIST', 'STORYFLOW', 'CHOICE')))):
        strings.append({'address': position, 'hex': hex(position), 'text': value, 'refs': [hex(n) for n in refs[position]]})
    position = end + 1
save(REPORT / 'native-literal-candidates.json', {'architecture': 'ARM32', 'segments': segments, 'strings': strings, 'note': 'ARM PC-relative literal/GOT leads only; validate actual callers before exclusions'})
out = WORK / 'main.disasm.txt'
with out.open('w', encoding='utf-8') as stream:
    for i in code:
        stream.write(f'{i.address:08x}  {i.mnemonic:8} {i.op_str}\n')
print(json.dumps({'segments': segments, 'literals': len(strings), 'font_and_interface_leads': [s for s in strings if any((t in s['text'] for t in ('KERNING', 'FONT', '名前', 'セーブ', '戻り', '削除')))]}, ensure_ascii=False, indent=2))
