raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, struct, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P.parent), str(P)]
from source_inventory import ROOT
from scan_text import metadata_literals
from capstone import *
from capstone.arm64_const import *

def disassemble(selected):
    methods = json.loads((P / 'native_method_map.json').read_text('utf8'))
    byaddr = collections.defaultdict(list)
    for row in methods:
        if row.get('address'):
            byaddr[row['address']].append(row['type'] + '.' + row['name'])
    addresses = sorted(byaddr)
    memory = (P / 'main.mem').read_bytes()
    strings = metadata_literals((ROOT / 'romfs_v102/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    out = []
    for method in methods:
        addr = method.get('address', 0)
        if not addr or method['type'] not in selected:
            continue
        end = next((v for v in addresses if v > addr), addr + 1000)
        constants = {}
        lines = []
        literals = []
        for ins in md.disasm(memory[addr:end], addr):
            extra = ''
            ops = ins.operands

            def reg(n):
                x = ins.reg_name(n)
                return 'x' + x[1:] if x.startswith('w') else x
            if ins.mnemonic in ('adrp', 'adr') and len(ops) == 2:
                constants[reg(ops[0].reg)] = ops[1].imm
            elif ins.mnemonic == 'mov' and len(ops) == 2:
                dest = reg(ops[0].reg)
                if ops[1].type == ARM64_OP_IMM:
                    constants[dest] = ops[1].imm
                elif ops[1].type == ARM64_OP_REG and reg(ops[1].reg) in constants:
                    constants[dest] = constants[reg(ops[1].reg)]
                else:
                    constants.pop(dest, None)
            elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[2].type == ARM64_OP_IMM):
                dest = reg(ops[0].reg)
                base = constants.get(reg(ops[1].reg))
                if base is not None:
                    constants[dest] = base + ops[2].imm
                else:
                    constants.pop(dest, None)
            elif ins.mnemonic == 'ldr' and len(ops) == 2 and (ops[1].type == ARM64_OP_MEM):
                dest = reg(ops[0].reg)
                base = constants.get(reg(ops[1].mem.base))
                value = None
                if base is not None:
                    at = base + ops[1].mem.disp
                    if 0 <= at <= len(memory) - 8:
                        value = struct.unpack_from('<Q', memory, at)[0]
                        if value & 18446744069414584320 == 0 and value >= 2684354561 and ((value - 2684354561) % 2 == 0):
                            index = (value - 2684354561) // 2
                            if index < len(strings):
                                extra = f' ; literal {index} {strings[index]!r}'
                                literals.append(dict(pc=hex(ins.address), literal=index, source=strings[index]))
                if value is not None:
                    constants[dest] = value
                else:
                    constants.pop(dest, None)
            elif ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
                dest = int(ins.op_str[1:], 16)
                if dest in byaddr:
                    extra = ' ; ' + ' | '.join(byaddr[dest])
                if ins.mnemonic == 'bl':
                    for i in range(19):
                        constants.pop('x' + str(i), None)
            elif ops and ops[0].type == ARM64_OP_REG and (ins.mnemonic not in ('str', 'stp', 'cmp', 'cmn', 'tst', 'cbz', 'cbnz', 'tbz', 'tbnz', 'blr', 'br')):
                constants.pop(reg(ops[0].reg), None)
            lines.append(f'{ins.address:x} {ins.mnemonic} {ins.op_str}{extra}')
        out.append(dict(method=method, literals=literals, disassembly=lines))
    return out
if __name__ == '__main__':
    selected = set(sys.argv[1:]) or {'MyUtageSaveLoad', '<>c__DisplayClass37_0', '<OpenCompleteDialogFromCloseConfirm>d__38', 'MyUguiSaveLoadItem', 'MyUguiSceneGalleryItem', 'MyUguiMemoryGallery'}
    out = disassemble(selected)
    (P / 'custom_consumer_literals.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
    for row in out:
        print(row['method']['type'] + '.' + row['method']['name'], row['literals'])
        print('\n'.join((x for x in row['disassembly'] if ' ; ' in x)))
