"""Execute original PACK lookup, sampled CRC and LZSS core on final font pack."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
from inspect_resume import DATA, SEGMENTS
from inspect_native import unpack_lzss
from build_resources import read_pack, sampled_crc
from intake import REPORT, record

def main():
    data = (WORK / 'build/resources_v1/FONT.BIN').read_bytes()
    entries = read_pack(data)
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    cpu.mem_map(0, 67108864)
    for kind, off, addr, _, size, _, _, _ in SEGMENTS:
        if kind == 1:
            cpu.mem_write(addr, DATA[off:off + size])
    base, output, stop = (50331648, 52428800, 67043328)
    cpu.mem_write(base, data)

    def call(address, args):
        for reg, value in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3), args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_MIPS_REG_SP, 66977792)
        cpu.reg_write(UC_MIPS_REG_RA, stop)
        cpu.emu_start(address, stop, count=3000000)
        assert cpu.reg_read(UC_MIPS_REG_PC) == stop
        return cpu.reg_read(UC_MIPS_REG_V0)
    assert call(243828, [base + 12, len(entries) * 144]) == struct.unpack_from('<I', data, 8)[0]
    proofs = []
    for entry in entries:
        expected = base + 12 + entry['index'] * 144
        found = call(212656, [0, entry['hash_fields'][1], base + 12, len(entries)])
        assert found == expected, entry
        offset, size = (entry['offset'], entry['size'])
        actual_crc = call(243828, [base + offset, size])
        assert actual_crc == entry['hash_fields'][0]
        raw = data[offset:offset + size]
        decoded = unpack_lzss(raw)
        if raw.startswith(b'LZSS'):
            cpu.mem_write(610156, bytes(4112))
            cpu.mem_write(output, bytes(len(decoded) + 32))
            for reg, value in [(UC_MIPS_REG_S0, base + offset), (UC_MIPS_REG_S1, output), (UC_MIPS_REG_S2, 589824), (UC_MIPS_REG_T0, base + offset + 8), (UC_MIPS_REG_T3, len(decoded))]:
                cpu.reg_write(reg, value)
            cpu.emu_start(219344, 219272, count=5000000)
            assert cpu.reg_read(UC_MIPS_REG_PC) == 219272, entry
            assert bytes(cpu.mem_read(output, len(decoded))) == decoded, entry
        proofs.append({'name': entry['name'], 'member_offset': offset, 'compressed_size': size, 'decoded_size': len(decoded), 'decoded_sha256': hashlib.sha256(decoded).hexdigest(), 'native_lookup_and_crc': True, 'native_lzss': raw.startswith(b'LZSS')})
    assert call(212656, [0, 4294967295, base + 12, len(entries)]) == 0
    report = {'status': 'PASS', 'font_pack_sha256': hashlib.sha256(data).hexdigest(), 'members': len(entries), 'directory_crc_native': True, 'negative_lookup_case': True, 'proofs': proofs, 'native_functions': {'lookup': '0x33EB0', 'sampled_crc': '0x3B874', 'lzss_core': '0x358D0..0x359C8'}, 'scope': 'Unrelocated original functions in isolated CPU memory; LZSS wrapper allocation bypassed and zero ring explicitly seeded', 'runtime_tested': False}
    (REPORT / '原生PACK与LZSS核验_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in report.items() if k != 'proofs'})
    record(f'最终FONT {len(entries)}成员已用原生PACK查找、首尾CRC和LZSS核心逐项回读，新增16字节对齐页全部吻合；不存在文件的反例查找返回空。该检查仍是隔离CPU核验，不是启动实测。')
if __name__ == '__main__':
    main()
