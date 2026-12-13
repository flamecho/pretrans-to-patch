"""Identify native relocated pointers and live A32 PC-relative string loads."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import defaultdict
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from capstone.arm import ARM_OP_REG, ARM_OP_MEM, ARM_REG_PC, ARM_REG_R0, ARM_REG_R1, ARM_REG_R2, ARM_REG_R3, ARM_REG_R12

def references(native):
    rows = []
    for field, kind in struct.iter_unpack('<II', native[372788:372788 + 52080]):
        if kind == 23:
            rows.append({'kind': 'reloc', 'field': field, 'source': struct.unpack_from('<I', native, field)[0]})
    cs = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    cs.detail = True
    cs.skipdata = True
    live = {}
    for ins in cs.disasm(native[:371424], 0):
        if ins.id == 0:
            live.clear()
            continue
        ops = ins.operands
        prior = dict(live)
        try:
            _, writes = ins.regs_access()
        except Exception:
            live.clear()
            continue
        for reg in writes:
            live.pop(reg, None)
        word = struct.unpack_from('<I', native, ins.address)[0]
        if word & 259981312 == 85917696 and len(ops) >= 2 and (ops[0].type == ARM_OP_REG):
            offset = ins.address + 8 + (word & 4095 if word & 1 << 23 else -(word & 4095))
            if 0 <= offset <= len(native) - 4:
                live[ops[0].reg] = offset
        elif len(ops) == 3 and all((op.type == ARM_OP_REG for op in ops)) and (ops[1].reg == ARM_REG_PC) and (ops[2].reg in prior) and ins.mnemonic.startswith('add'):
            field = prior[ops[2].reg]
            target = ins.address + 8 + struct.unpack_from('<I', native, field)[0] & 4294967295
            rows.append({'kind': 'pc', 'field': field, 'reader': ins.address, 'source': target})
        elif ins.mnemonic.startswith('mov') and len(ops) == 2 and all((op.type == ARM_OP_REG for op in ops)):
            if ops[1].reg in prior:
                live[ops[0].reg] = prior[ops[1].reg]
        if ins.mnemonic in ('bl', 'blx'):
            for reg in (ARM_REG_R0, ARM_REG_R1, ARM_REG_R2, ARM_REG_R3, ARM_REG_R12):
                live.pop(reg, None)
        if ins.mnemonic in ('b', 'bx', 'pop') or (ins.mnemonic.startswith('ldr') and ops and (ops[0].type == ARM_OP_REG) and (ops[0].reg == ARM_REG_PC)):
            live.clear()
    return rows
if __name__ == '__main__':
    import json
    from pathlib import Path
    work = Path(__file__).resolve().parents[1] / _ptp_config.value('input_0ebebbd5a5')
    data = (work / 'main.flat').read_bytes()
    rows = references(data)
    (work / 'native_exact_references.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
    fields = defaultdict(set)
    for row in rows:
        if 419236 <= row['source'] < 527960:
            fields[row['field']].add(row['source'])
    print('references', len(rows), 'shared literal fields', [(hex(k), [hex(p) for p in v]) for k, v in fields.items() if len(v) > 1][:12])
