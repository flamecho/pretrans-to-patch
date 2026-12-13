"""Run only isolated native decompression functions in a CPU memory model."""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import GAME, REPORT, save, progress
DEPENDENCIES = Path(_ptp_config.value('input_6033685403'))
sys.path.insert(0, str(DEPENDENCIES))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_MEM_INVALID, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_EBP
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def main():
    source = (GAME / 'grimmDC.exe').read_bytes()
    intake = json.loads((REPORT / 'intake.json').read_text('utf8'))
    pe = intake['pe']
    base = pe['image_base']
    memory = Uc(UC_ARCH_X86, UC_MODE_32)
    memory.mem_map(base, 33554432)
    memory.mem_write(base, source[:4096])
    for section in pe['sections']:
        offset, size = (section['raw_offset'], section['raw_size'])
        memory.mem_write(base + section['rva'], source[offset:offset + size])
    decrypted = (WORK / 'decrypted-first-stage.bin').read_bytes()
    memory.mem_write(21483520, decrypted)
    memory.mem_map(50331648, 1048576)
    stop = 36700160
    stack = 51376128
    memory.mem_write(stack, struct.pack('<III', stop, 21484024, 17887252))
    memory.reg_write(UC_X86_REG_ESP, stack)
    failures = []

    def invalid(uc, access, address, size, value, user):
        failures.append({'access': access, 'address': hex(address), 'size': size, 'pc': hex(uc.reg_read(UC_X86_REG_EIP))})
        return False
    memory.hook_add(UC_HOOK_MEM_INVALID, invalid)
    memory.emu_start(21483685, stop, timeout=20000000, count=100000000)
    assert memory.reg_read(UC_X86_REG_EIP) == stop, ('Function did not return', failures)
    size = memory.reg_read(UC_X86_REG_EAX)
    assert 0 < size < 3670016, size
    output = bytes(memory.mem_read(17887252, size))
    (WORK / 'unpacked-stage-two.bin').write_bytes(output)
    print('PURE_DECOMPRESSOR_OUTPUT', size)
    for instruction in Cs(CS_ARCH_X86, CS_MODE_32).disasm(output[5669:5744], 17892921):
        print(hex(instruction.address), instruction.mnemonic, instruction.op_str)
    save(REPORT / 'packed-resource-analysis.json', {'decompressor_entry': '0x147d0a5', 'output_address': '0x110f014', 'output_bytes': size, 'invalid_accesses': failures, 'native_os_calls_executed': False, 'game_launched': False})
    progress('已用隔离CPU模型执行主程序内纯解压函数，恢复下一层静态资源数据；没有启动主程序或调用其系统接口。继续恢复完整脚本及原生字体调用。')
    decoded = (WORK / 'decoded-stage-two.bin').read_bytes()
    memory.mem_write(17887252, decoded)
    memory.reg_write(UC_X86_REG_EBP, 17887252 - 173539328 & 4294967295)
    memory.reg_write(UC_X86_REG_ESP, stack - 256)
    memory.reg_write(UC_X86_REG_EAX, 1979711488)
    try:
        memory.emu_start(17893979, stop, timeout=10000000, count=100000000)
    except Exception as error:
        print('SELF_DECODE_STOP', type(error).__name__, str(error))
    pc = memory.reg_read(UC_X86_REG_EIP)
    print('SELF_DECODE_PC', hex(pc), failures)
    (WORK / 'static-image.bin').write_bytes(bytes(memory.mem_read(base, 20971520)))
    (WORK / 'decoded-stage-three.bin').write_bytes(bytes(memory.mem_read(17887252, size)))
    if base <= pc < base + 33554432:
        for instruction in Cs(CS_ARCH_X86, CS_MODE_32).disasm(bytes(memory.mem_read(pc, 140)), pc):
            print(hex(instruction.address), instruction.mnemonic, instruction.op_str)
if __name__ == '__main__':
    main()
