"""Read-only AArch64 reference and consumer evidence for this source revision."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM
WORK = Path(__file__).resolve().parent

def disassembler():
    cs = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    cs.detail = True
    cs.skipdata = True
    return cs

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--at', type=lambda x: int(x, 0))
    parser.add_argument('--count', type=int, default=100)
    args = parser.parse_args()
    native = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    cs = disassembler()
    if args.at is not None:
        for ins in cs.disasm(native[args.at:args.at + 4 * args.count], args.at):
            print(f'{ins.address:08x}  {ins.mnemonic:8s} {ins.op_str}')
        return
    text_size = struct.unpack_from('<I', nso, 24)[0]
    references = []
    live = {}
    for ins in cs.disasm(native[:text_size], 0):
        if not ins.id:
            live.clear()
            continue
        prior = dict(live)
        _, writes = ins.regs_access()
        for reg in writes:
            live.pop(reg, None)
        ops = ins.operands
        if ins.mnemonic in ('adrp', 'adr') and len(ops) == 2:
            live[ops[0].reg] = {'value': ops[1].imm, 'origin': ins.address, 'page': ins.mnemonic == 'adrp'}
            if ins.mnemonic == 'adr':
                references.append({'kind': 'adr', 'source': ops[1].imm, 'reader': ins.address})
        elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[0].type == ops[1].type == ARM64_OP_REG) and (ops[2].type == ARM64_OP_IMM) and (ops[1].reg in prior):
            source = prior[ops[1].reg]
            shift = ops[2].shift.value if ops[2].shift else 0
            value = source['value'] + (ops[2].imm << shift)
            live[ops[0].reg] = {'value': value, 'origin': source['origin'], 'page': False}
            if source['page']:
                references.append({'kind': 'adrp_add', 'source': value, 'reader': ins.address, 'page_reader': source['origin'], 'register': ins.reg_name(ops[0].reg)})
        elif ins.mnemonic == 'mov' and len(ops) == 2 and (ops[0].type == ops[1].type == ARM64_OP_REG) and (ops[1].reg in prior):
            live[ops[0].reg] = prior[ops[1].reg]
        elif ins.mnemonic == 'ldr' and len(ops) == 2:
            field = None
            if ops[1].type == ARM64_OP_MEM and ops[1].mem.base in prior and (not ops[1].mem.index):
                source = prior[ops[1].mem.base]
                field = source['value'] + ops[1].mem.disp
            elif ops[1].type == ARM64_OP_IMM:
                field = ops[1].imm
            if field is not None and 0 <= field <= len(native) - 8 and ins.reg_name(ops[0].reg).startswith('x'):
                value = struct.unpack_from('<Q', native, field)[0]
                if 0 <= value < len(native):
                    references.append({'kind': 'pointer_load', 'source': value, 'field': field, 'reader': ins.address})
        if ins.mnemonic in ('bl', 'blr'):
            for reg in list(live):
                name = ins.reg_name(reg)
                if name.startswith(('x', 'w')) and name[1:].isdigit() and (int(name[1:]) <= 18):
                    live.pop(reg, None)
        if ins.mnemonic in ('b', 'br', 'ret'):
            live.clear()
    mod = struct.unpack_from('<I', native, 4)[0]
    assert native[mod:mod + 4] == b'MOD0'
    dynamic = mod + struct.unpack_from('<i', native, mod + 4)[0]
    tags = {}
    pos = dynamic
    while True:
        tag, value = struct.unpack_from('<QQ', native, pos)
        pos += 16
        if not tag:
            break
        tags[tag] = value
    relocations = []
    if 7 in tags:
        assert tags[9] == 24
        for pos in range(tags[7], tags[7] + tags[8], 24):
            field, info, addend = struct.unpack_from('<QQq', native, pos)
            kind = info & 4294967295
            entry = {'field': field, 'kind': kind, 'source': addend, 'entry': pos}
            relocations.append(entry)
            if kind == 1027:
                references.append(dict(entry, kind='rela_relative'))
    if 36 in tags:
        assert tags[37] == 8
        base = 0
        for pos in range(tags[36], tags[36] + tags[35], 8):
            value = struct.unpack_from('<Q', native, pos)[0]
            if value & 1:
                fields = [base + bit * 8 for bit in range(63) if value & 1 << bit + 1]
                base += 63 * 8
            else:
                fields = [value]
                base = value + 8
            for field in fields:
                target = struct.unpack_from('<Q', native, field)[0]
                relocations.append({'kind': 'relr', 'field': field, 'source': target, 'entry': pos})
                references.append({'kind': 'relr_pointer', 'field': field, 'source': target, 'entry': pos})
    output = {'text_size': text_size, 'mod0': mod, 'dynamic': dynamic, 'dynamic_tags': tags, 'relocations': relocations, 'references': references}
    (WORK / 'native_references.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    strings = json.loads((WORK / 'native_ui_multichar.json').read_text('utf-8'))
    by_target = defaultdict(list)
    for ref in references:
        by_target[ref['source']].append(ref)
    for row in strings:
        row['references'] = by_target[row['offset']]
        end = row['offset'] + len(row['source'].encode('utf-8'))
        row['interior_references'] = [ref for ref in references if row['offset'] < ref['source'] <= end]
    (WORK / 'native_ui_xrefs.json').write_text(json.dumps(strings, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'mod0': hex(mod), 'dynamic': hex(dynamic), 'relocation_kinds': Counter((r['kind'] for r in relocations)), 'references': len(references), 'multichar': len(strings), 'referenced_multichar': sum((bool(r['references']) for r in strings)), 'interior_referenced_multichar': sum((bool(r['interior_references']) for r in strings))}, ensure_ascii=False))
    for row in strings:
        if row['offset'] in (614940, 628060, 666291, 666039, 674329, 653442):
            print(json.dumps(row, ensure_ascii=False))
if __name__ == '__main__':
    main()
