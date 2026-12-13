"""Compare layout arithmetic against the original MIPS instruction blocks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import math
import struct
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import UC_MIPS_REG_S0, UC_MIPS_REG_S2, UC_MIPS_REG_F20, UC_MIPS_REG_F14
from build_scenario_layout import f32
WORK = Path(__file__).resolve().parent

def main():
    data = (WORK / 'EBOOT.analysis.elf').read_bytes()
    checks = []
    for base in [142606336, 142704640]:
        uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        uc.mem_map(base, 8388608)
        uc.mem_write(base, data[192:2972600])
        obj = base + 4194304
        uc.reg_write(UC_MIPS_REG_S0, obj)
        scale = f32(17 / 18)
        uc.reg_write(UC_MIPS_REG_F20, struct.unpack('<I', struct.pack('<f', scale))[0])
        for advance in range(0, 33):
            for pen in [0, 6, 105, 322, 459]:
                uc.reg_write(UC_MIPS_REG_S2, advance)
                uc.mem_write(obj + 784, struct.pack('<h', pen))
                uc.emu_start(base + 773920, base + 773976, count=40)
                actual = struct.unpack('<h', bytes(uc.mem_read(obj + 784, 2)))[0]
                expected = math.trunc(f32(pen + f32(advance * scale)))
                assert actual == expected, (base, advance, pen, actual, expected)
                checks.append(['normal', base, advance, pen, actual])
            for size in [23, 26]:
                delta = f32(f32(size / 17) - 1)
                uc.mem_write(obj + 736, struct.pack('<f', delta))
                for extra in [0, 5, 11, 97]:
                    uc.reg_write(UC_MIPS_REG_S2, advance)
                    uc.reg_write(UC_MIPS_REG_F14, struct.unpack('<I', struct.pack('<f', delta))[0])
                    uc.mem_write(obj + 742, struct.pack('<h', extra))
                    uc.emu_start(base + 774156, base + 774212, count=40)
                    actual = struct.unpack('<h', bytes(uc.mem_read(obj + 742, 2)))[0]
                    expected = math.trunc(f32(extra + f32(advance * delta)))
                    assert actual == expected, (base, advance, size, extra, actual, expected)
                    checks.append(['emphasis', base, advance, size, extra, actual])
    evidence = {'status': 'PASS', 'isolated_native_instruction_checks': len(checks), 'bases': ['0x08800000', '0x08818000'], 'instructions': ['0xBCF20..0xBCF54', '0xBD00C..0xBD040'], 'floating_point': 'IEEE754 single precision, native truncation', 'runtime_tested': False, 'checks': checks}
    (WORK / 'text_audit/native_metrics_cpu.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print({k: v for k, v in evidence.items() if k != 'checks'})
if __name__ == '__main__':
    main()
