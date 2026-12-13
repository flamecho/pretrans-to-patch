"""Static literal-slot references after source ELF-relative relocations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import bisect
import collections
import json
import struct
import itertools
import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64_const import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM
import native_inspect as n
from audit_surfaces import dump

def main():
    literals = json.loads((n.WORK / 'metadata_literals.json').read_text(encoding='utf-8'))
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    regs = {}
    refs = collections.defaultdict(list)
    addresses = sorted(n.METHODS)
    full_span = '--full-span' in sys.argv
    code_size = struct.unpack_from('<I', (n.WORK / 'exefs/main').read_bytes(), 24)[0]
    streams = [md.disasm(n.DATA[20512768:code_size], 20512768)] if full_span else [md.disasm(n.DATA[20512768:21004288], 20512768), md.disasm(n.DATA[24969216:25067520], 24969216)]
    for ins in itertools.chain(*streams):
        if ins.address in n.METHODS:
            regs.clear()
        ops = ins.operands
        result = None
        dest = ops[0].reg if ops and ops[0].type == ARM64_OP_REG else None
        if ins.mnemonic in ('adrp', 'adr'):
            result = ops[1].imm
        elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[1].type == ARM64_OP_REG) and (ops[2].type == ARM64_OP_IMM):
            if ops[1].reg in regs:
                result = regs[ops[1].reg] + ops[2].imm
        elif ins.mnemonic == 'mov' and len(ops) == 2 and (ops[1].type == ARM64_OP_REG):
            result = regs.get(ops[1].reg)
        elif ins.mnemonic == 'ldr' and len(ops) == 2 and (ops[1].type == ARM64_OP_MEM) and (not ops[1].mem.index):
            base = regs.get(ops[1].mem.base)
            if base is not None:
                a = base + ops[1].mem.disp
                if 0 <= a <= len(n.RELOCATED) - 8:
                    result = struct.unpack_from('<Q', n.RELOCATED, a)[0]
                    if 0 <= result <= len(n.RELOCATED) - 8:
                        token = struct.unpack_from('<Q', n.RELOCATED, result)[0]
                        idx = (token & 536870911) >> 1
                        if token >> 29 == 5 and token & 1 and (idx < len(literals)):
                            method = addresses[bisect.bisect_right(addresses, ins.address) - 1]
                            refs[idx].append({'rva': hex(ins.address), 'got': hex(a), 'slot': hex(result), 'method_rva': hex(method), 'method': n.METHODS[method]})
        if dest is not None and ins.mnemonic not in ('cmp', 'cmn', 'tst', 'str', 'strb', 'strh', 'stp'):
            regs.pop(dest, None)
            if result is not None:
                regs[dest] = result
        if ins.mnemonic == 'bl':
            for r in list(regs):
                if md.reg_name(r) in {f'x{i}' for i in range(19)}:
                    regs.pop(r, None)
        if ins.mnemonic == 'ret':
            regs.clear()
    out = []
    for idx, rows in sorted(refs.items()):
        out.append({**literals[idx], 'xrefs': rows})
    dump('game_literal_xrefs_fullspan.json' if full_span else 'game_literal_xrefs.json', out)
    for r in out:
        t = r['text']
        if len(t) < 200 and any(('\u3040' <= c <= '鿿' for c in t)) and (not t.startswith('AdvRun:')):
            print(r['index'], repr(t), sorted({x['method'].split(' :: ')[0] for x in r['xrefs']}))
    print('literal refs', len(out))
if __name__ == '__main__':
    main()
