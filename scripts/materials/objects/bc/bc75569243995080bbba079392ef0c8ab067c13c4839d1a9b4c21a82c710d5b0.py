"""Execute the real native CZ2 descriptor loop with package chunk counts only."""
from pathlib import Path
import sys
import struct
import json
WORK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_INVALID
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_SP, UC_ARM64_REG_PC
import yamiiro_cz_font as cz

def native_probe(count):
    machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    flat = (WORK / 'main.flat').read_bytes()
    machine.mem_map(0, 4194304)
    machine.mem_write(0, flat)
    obj, table, metadata, stack = (5242880, 6291456, 7340032, 8388608)
    machine.mem_map(obj, 4096)
    machine.mem_map(table, 36864)
    machine.mem_map(metadata, 65536)
    machine.mem_map(stack, 65536)
    machine.mem_write(obj + 8, struct.pack('<Q', table))
    machine.mem_write(obj + 16, struct.pack('<I', count))
    machine.mem_write(obj + 88, struct.pack('<Q', metadata))
    machine.mem_write(metadata, b''.join((struct.pack('<II', 100, 220000) for _ in range(count))))
    machine.reg_write(UC_ARM64_REG_X0, obj)
    machine.reg_write(UC_ARM64_REG_X1, 1)
    machine.reg_write(UC_ARM64_REG_SP, stack + 32768)
    overrun = []

    def invalid(uc, access, address, size, value, user):
        overrun.append({'pc': uc.reg_read(UC_ARM64_REG_PC), 'address': address, 'bytes': size, 'record_index': (address - table) // 144})
        return False
    machine.hook_add(UC_HOOK_MEM_INVALID, invalid)
    error = None
    try:
        machine.emu_start(866560, 866708, count=100000)
    except Exception as caught:
        error = str(caught)
    return {'chunks': count, 'capacity': 256, 'completed': machine.reg_read(UC_ARM64_REG_PC) == 866708, 'out_of_bounds': overrun, 'error': error}
if __name__ == '__main__':
    results = [native_probe(count) for count in (112, 256, 270, 318)]
    assert results[0]['completed'] and results[1]['completed']
    assert all((r['out_of_bounds'][0]['record_index'] == 256 for r in results[2:]))
    assert all((r['out_of_bounds'][0]['pc'] == 866616 for r in results[2:]))
    evidence = {'native_allocator': '0xd3814: alloc 0x9010 bytes; 0x10 header + 256 records * 0x90', 'native_fixed_pool': '0xd38cc: 0x9000 byte pool stride', 'descriptor_loop': '0xd3938 stores index at records[index*0x90+0x80], no capacity bound', 'tests': results, 'runtime_tested': False}
    (Path(__file__).parent / 'native_chunk_overflow_proof.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
