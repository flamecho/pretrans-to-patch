raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys, struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from capstone.arm import ARM_OP_MEM, ARM_REG_PC
work = Path(_ptp_config.value('input_d77998cb8b'))
data = (work / 'main.flat').read_bytes()
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = True
md.skipdata = True
for argument in sys.argv[1:]:
    a, b = (int(v, 16) for v in argument.split(':'))
    for i in md.disasm(data[a:b], a):
        note = ''
        if i.id and i.mnemonic in ('ldr', 'vldr') and (len(i.operands) == 2) and (i.operands[1].type == ARM_OP_MEM):
            m = i.operands[1].mem
            if m.base == ARM_REG_PC and (not m.index):
                off = i.address + 8 + m.disp
                if 0 <= off <= len(data) - 4:
                    u = struct.unpack_from('<I', data, off)[0]
                    f = struct.unpack_from('<f', data, off)[0]
                    note = f' ; @{off:x} u32={u:#x} f32={f:g}'
        print(f'{i.address:08x} {i.mnemonic:10} {i.op_str}{note}')
