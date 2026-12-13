raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import capstone, struct, sys
d = open('eboot_elf.bin', 'rb').read()
off, va, sz = (224, 2164260864, 1535844)
code = d[off:off + sz]
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
targets = {}
last = {}
for insn in md.disasm(code, va):
    m = insn.mnemonic
    if m in ('movw', 'movt'):
        ops = insn.op_str.split(', ')
        if len(ops) >= 2:
            reg = ops[0].lstrip('#')
            try:
                val = int(ops[1].lstrip('#'), 0)
            except:
                continue
            if m == 'movw':
                last[reg] = (val, insn.address)
            elif reg in last:
                lo, addr = last[reg]
                full = val << 16 | lo
                targets.setdefault(full, []).append((addr + 4, 'movw/movt'))
                del last[reg]
    elif m in ('add', 'sub') and 'pc' in insn.op_str:
        pass
import re
want = set()
names = {2165804896: 'vo.awb', 2165804924: 'sc.cpk', 2165804952: 'union.cpk', 2165805092: 'lt.bin', 2165805120: 'pr.bin', 2165805148: 'se.awb', 1120016: 'charset', 1098836: 'voice_not_exist'}
for a in [2165804896, 2165804924, 2165804952, 2165805092, 2165805120, 2165805148]:
    print(names[a], hex(a), 'movw/movt refs:', [hex(x) for x, _ in targets.get(a, [])])
print('total targets', len(targets))
