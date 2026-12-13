raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import gzip
import pickle
import struct
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_a608faec7e'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import *
with gzip.open(WORK / (sys.argv[1] if len(sys.argv) > 1 else 'cpu-analysis-checkpoint-scheduled-v2.pkl.gz'), 'rb') as f:
    state = pickle.load(f)

def read(a, n):
    return next((raw[a - b:a - b + n] for b, size, p, raw in state['memory'] if b <= a and a + n <= b + size))
uc = Uc(UC_ARCH_X86, UC_MODE_32)
uc.context_restore(state['context'])
regs = {name: uc.reg_read(reg) for name, reg in [('pc', UC_X86_REG_EIP), ('sp', UC_X86_REG_ESP), ('bp', UC_X86_REG_EBP), ('a', UC_X86_REG_EAX), ('b', UC_X86_REG_EBX), ('c', UC_X86_REG_ECX), ('d', UC_X86_REG_EDX), ('si', UC_X86_REG_ESI), ('di', UC_X86_REG_EDI)]}
print('REGS', {k: hex(v) for k, v in regs.items()})
print('STACK', [hex(x) for x in struct.unpack('<24I', read(regs['sp'], 96))])
print('MODULES', {k: hex(v) for k, v in state['modules'].items()})
md = Cs(CS_ARCH_X86, CS_MODE_32)
md.skipdata = True
for a, n in [(18410560, 200), (18410768, 160)]:
    print('DISASM', hex(a))
    for i in md.disasm(read(a, n), a):
        print(hex(i.address), i.mnemonic, i.op_str)
