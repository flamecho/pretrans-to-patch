"""Trace sideA's actual metadata31 usages and native localization/display calls."""
from pathlib import Path
import bisect, collections, json, struct, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P), str(P.parent)]
from source_inventory import ROOT
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64_const import *

def trace(selected=None, all_game=False):
    methods = json.loads((P / 'native_method_map.json').read_text('utf8'))
    mem = (P / 'main.mem').read_bytes()
    literals = [r['source'] for r in json.loads((P / 'metadata_literals.json').read_text('utf8'))]
    byaddr = collections.defaultdict(list)
    for m in methods:
        if m.get('address'):
            byaddr[m['address']].append(m)
    addrs = sorted(byaddr)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    results = []
    calls = []
    for m in methods:
        if not m.get('address'):
            continue
        if not (all_game and m['module'] == 'Assembly-CSharp.dll') and (selected is None or m['type'] not in selected):
            continue
        start = m['address']
        i = bisect.bisect_right(addrs, start)
        declared_end = addrs[i] if i < len(addrs) else start + 2000
        sparse_boundary = declared_end - start > 65536
        end = min(declared_end, start + 65536)
        regs = {}
        lines = []
        refs = []
        furthest = start
        for ins in md.disasm(mem[start:end], start):
            extra = ''
            ops = ins.operands

            def rn(r):
                n = ins.reg_name(r)
                return 'x' + n[1:] if n.startswith('w') else n
            if ins.mnemonic in ('adrp', 'adr') and len(ops) == 2:
                regs[rn(ops[0].reg)] = ('int', ops[1].imm)
            elif ins.mnemonic == 'mov' and len(ops) == 2:
                dst = rn(ops[0].reg)
                if ops[1].type == ARM64_OP_IMM:
                    regs[dst] = ('int', ops[1].imm)
                elif ops[1].type == ARM64_OP_REG and rn(ops[1].reg) in regs:
                    regs[dst] = regs[rn(ops[1].reg)]
                else:
                    regs.pop(dst, None)
            elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[2].type == ARM64_OP_IMM):
                dst = rn(ops[0].reg)
                value = regs.get(rn(ops[1].reg))
                if value and value[0] == 'int':
                    regs[dst] = ('int', value[1] + ops[2].imm)
                else:
                    regs.pop(dst, None)
            elif ins.mnemonic == 'ldr' and len(ops) == 2 and (ops[1].type == ARM64_OP_MEM):
                dst = rn(ops[0].reg)
                base = regs.get(rn(ops[1].mem.base))
                value = None
                if base and base[0] == 'int':
                    pos = base[1] + ops[1].mem.disp
                    if 0 <= pos < len(mem) - 8:
                        n, = struct.unpack_from('<Q', mem, pos)
                        if 2684354561 <= n < 2684354561 + len(literals) * 2 and (n - 2684354561) % 2 == 0:
                            lid = (n - 2684354561) // 2
                            value = ('literal', lid)
                            extra = f' ; literal{lid} {literals[lid]!r}'
                            refs.append(dict(pc=hex(ins.address), literal=lid, source=literals[lid]))
                        else:
                            value = ('int', n)
                if value:
                    regs[dst] = value
                else:
                    regs.pop(dst, None)
            elif ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
                dest = int(ins.op_str[1:], 16)
                targets = byaddr.get(dest, [])
                if targets:
                    extra = ' ; ' + ' | '.join((r['type'] + '.' + r['name'] for r in targets))
                if any(('LocalizeText' in r['name'] for r in targets)):
                    key = regs.get('x1')
                    calls.append(dict(pc=hex(ins.address), owner=m['type'] + '.' + m['name'], method_id=m['id'], target=[r['type'] + '.' + r['name'] for r in targets], key_literal=key[1] if key and key[0] == 'literal' else None, source=literals[key[1]] if key and key[0] == 'literal' else None, arg0=regs.get('x0'), arg1=key, arg2=regs.get('x2')))
                if ins.mnemonic == 'bl':
                    for q in range(19):
                        regs.pop('x' + str(q), None)
            elif ops and ops[0].type == ARM64_OP_REG and (ins.mnemonic not in ('str', 'stp', 'cmp', 'cmn', 'tst', 'cbz', 'cbnz', 'tbz', 'tbnz', 'blr', 'br')):
                regs.pop(rn(ops[0].reg), None)
            lines.append(f'{ins.address:x} {ins.mnemonic} {ins.op_str}{extra}')
            if ins.mnemonic in ('b', 'b.eq', 'b.ne', 'b.lt', 'b.le', 'b.gt', 'b.ge', 'b.hs', 'b.lo', 'cbz', 'cbnz', 'tbz', 'tbnz'):
                if ops and ops[-1].type == ARM64_OP_IMM:
                    target = ops[-1].imm
                    if start <= target < end:
                        furthest = max(furthest, target)
            if sparse_boundary and ins.address >= furthest and (ins.mnemonic in ('ret', 'br') or (ins.mnemonic == 'b' and ops[-1].type == ARM64_OP_IMM and (not start <= ops[-1].imm < end))):
                break
        results.append(dict(method=m, literals=refs, disassembly=lines, sparse_method_boundary=sparse_boundary, decoded_end=hex(ins.address + 4)))
    return (results, calls)

def main():
    select = {'AdvCommandText', 'AdvParser', 'LanguageManagerBase', 'AdvCharacterInfo', 'AdvPage', '<GetTextStrings>d__18', 'InputName', 'InputNameInConfig', 'TextChecker'}
    result, calls = trace(select, all_game=True)
    (P / 'native_all_game_trace.json').write_text(json.dumps(result, ensure_ascii=False) + '\n', encoding='utf8')
    (P / 'native_localize_calls.json').write_text(json.dumps(calls, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('methods', len(result), 'localize calls', len(calls), 'literal-resolved', sum((r['source'] is not None for r in calls)))
    for r in calls:
        print(r['owner'], r['source'], r['target'], r['arg0'])
if __name__ == '__main__':
    main()
