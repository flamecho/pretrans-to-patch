"""Read only our own CPU checkpoint; inspect packed-loader thread state."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import gzip
import pickle
import json
import struct
import sys
from collections import deque
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_1f5377782e'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_EBP, UC_X86_REG_ESP
with gzip.open(WORK / 'cpu-analysis-checkpoint.pkl.gz', 'rb') as stream:
    state = pickle.load(stream)

def read(address, length):
    for start, size, perm, raw in state['memory']:
        if start <= address and address + length <= start + size:
            return raw[address - start:address - start + length]
    raise ValueError(hex(address))

def disasm(address, length):
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.skipdata = True
    print('DISASM', hex(address))
    for ins in md.disasm(read(address, length), address):
        print(f'{ins.address:#x}: {ins.mnemonic} {ins.op_str}')
uc = Uc(UC_ARCH_X86, UC_MODE_32)
uc.context_restore(state['context'])
print('registers', {key: hex(uc.reg_read(reg)) for key, reg in (('pc', UC_X86_REG_EIP), ('bp', UC_X86_REG_EBP), ('sp', UC_X86_REG_ESP))})
for address in [17890983, 18286394]:
    disasm(address, 180)
report = WORK.parent / '解析报告' / 'GrimmDC_PC_汉化_20261206' / 'cpu-resource-unpack-progress.json'
recent = deque(maxlen=3)
threads = []
with report.open('r', encoding='utf-8-sig') as stream:
    lines = iter(stream)
    for line in lines:
        if '"symbol": "CreateThread"' in line:
            block = [next(lines) for _ in range(6)]
            args = [int(x.strip().strip(',').strip('"'), 16) for x in block[1:5]]
            threads.append(args)
print('threads', json.dumps(threads))
(WORK / 'cpu-thread-arguments.json').write_text(json.dumps(threads, indent=2), encoding='utf-8')
for args in threads:
    print('thread', [hex(a) for a in args])
    disasm(args[3], 64)
