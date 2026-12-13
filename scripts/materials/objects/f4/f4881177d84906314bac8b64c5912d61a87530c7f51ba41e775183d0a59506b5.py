"""扫描 BOOT.BIN：找 2-bit 分派器（andi #3 后接 sll #2 / 跳转表）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
BIN = 'PSP_GAME/SYSDIR/BOOT.BIN'
d = open(BIN, 'rb').read()
BASE_OFF = 96
TEXT_OFF = 96
TEXT_LEN = 1731312
code = d[TEXT_OFF:TEXT_OFF + TEXT_LEN]
md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 + CS_MODE_LITTLE_ENDIAN)
md.skipdata = True
ins = []
for i in md.disasm(code, 0):
    ins.append((i.address, i.mnemonic, i.op_str, i.size))
print('insns', len(ins))
n = len(ins)
hits = []
for k, (a, m, o, s) in enumerate(ins):
    if m == 'andi' and re.search(',\\s*3$', o):
        hits.append(k)
print('andi #3 count', len(hits))
cand = []
for k in hits:
    win = ins[max(0, k - 8):k + 10]
    txt = ' | '.join(('%s %s' % (m, o) for _, m, o, _ in win))
    if re.search('sll\\s+\\$\\w+,\\s*\\$\\w+,\\s*2\\b', txt) or re.search('jr\\s+\\$', txt):
        cand.append((k, txt))
print('で cand', len(cand))
for k, txt in cand[:40]:
    print('\n@%#x' % ins[k][0], txt)
