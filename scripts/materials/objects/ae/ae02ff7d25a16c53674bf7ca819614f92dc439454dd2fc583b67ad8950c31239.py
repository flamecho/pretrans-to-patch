"""Isolated native font measurement and message parser; no game/graphics run."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import *
from inspect_resume import DATA, SEGMENTS
from inspect_native import unpack_lzss
from native_font import inspect_lfd
from build_font import encode
from intake import REPORT, record

def main():
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    cpu.mem_map(0, 67108864)
    for kind, off, addr, _, size, _, _, _ in SEGMENTS:
        if kind == 1:
            cpu.mem_write(addr, DATA[off:off + size])
    stop = 67043328
    font_address, font_table, texture_table = (50331648, 51380224, 52428800)
    buffer = 53477376
    font = unpack_lzss((WORK / 'build/font_v1/MIDDLE.HFD').read_bytes())
    info = inspect_lfd(font)
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    cpu.mem_write(font_address, font)
    cpu.mem_write(554000, struct.pack('<I', font_table))
    cpu.mem_write(font_table, struct.pack('<3I', font_address, font_address + info['records_start'], texture_table))
    cpu.mem_write(553036, struct.pack('<I', 0))
    state = bytearray(60)
    struct.pack_into('<f', state, 32, 1.0)
    struct.pack_into('<I', state, 48, 1)
    cpu.mem_write(553040, bytes(state))

    def thread_selector(uc, address, size, user):
        uc.reg_write(UC_MIPS_REG_V0, 0)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    cpu.hook_add(UC_HOOK_CODE, thread_selector, begin=65884, end=65884)

    def call(address, args, limit=200000):
        for r, v in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0), args):
            cpu.reg_write(r, v)
        cpu.reg_write(UC_MIPS_REG_SP, 66977792)
        cpu.reg_write(UC_MIPS_REG_RA, stop)
        cpu.emu_start(address, stop, count=limit)
        assert cpu.reg_read(UC_MIPS_REG_PC) == stop, (hex(address), hex(cpu.reg_read(UC_MIPS_REG_PC)))
        return cpu.reg_read(UC_MIPS_REG_V0)
    measured = {}
    for char in list(mapping) + [' ']:
        raw = b' ' if char == ' ' else bytes.fromhex(mapping[char]['bytes'])
        cpu.mem_write(buffer, raw + b'\x00')
        actual = call(50932, [buffer])
        measured[char] = actual
    print('Native widths', {c: measured.get(c) for c in '中文字，。A19 !g'}, flush=True)
    (WORK / 'native_advances.json').write_text(json.dumps(measured, ensure_ascii=False, indent=2), 'utf-8')
    ledger = json.loads((WORK / 'translation_layout.json').read_text('utf-8'))
    failures = []
    parser_cases = 0
    line_dest, line_count, option_count = (54525952, 55574528, 55574544)
    lines = set()
    for row in ledger['records']:
        if row['modes'] == ['LABEL']:
            continue
        text = row['target_wrapped'].replace('@Vs00', '晶' * 5).replace('@Vs01', '晶' * 5)
        raw = encode(text, mapping)
        cpu.mem_write(buffer, raw + b'\x00')
        cpu.mem_write(line_dest, bytes(72 * 32))
        cpu.mem_write(line_count, bytes(4))
        cpu.mem_write(option_count, bytes(4))
        call(388480, [0, buffer, line_dest, line_count, option_count])
        count = struct.unpack('<I', bytes(cpu.mem_read(line_count, 4)))[0]
        assert count <= 12, (row['file'], row['pool_offset'], count)
        expected = []
        for metric in row['metrics']:
            visible = metric['text'].replace('@Vs00', '晶' * 5).replace('@Vs01', '晶' * 5)
            expected.append(encode(visible, mapping))
        actual = [bytes(cpu.mem_read(line_dest + i * 72, 43)).split(b'\x00', 1)[0] for i in range(count)]
        assert actual == expected, (row['file'], row['pool_offset'], actual, expected)
        for line in actual:
            lines.add(line)
            cpu.mem_write(buffer, line + b'\x00')
            width = call(50932, [buffer])
            if width > row['width']:
                failures.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'width': width, 'limit': row['width'], 'target': row['target_wrapped']})
        parser_cases += 1
    result = {'status': 'PASS' if not failures else 'NATIVE_WIDTH_REVISIONS_NEEDED', 'glyph_width_cases': len(measured), 'original_message_parser_cases': parser_cases, 'unique_native_rows': len(lines), 'failures': failures, 'runtime_tested': False, 'scope': 'Original native C6F4/C144/BDD8 width code and 5ED80 line parser, unrelocated memory harness, thread selector stubbed; graphics disabled'}
    (REPORT / '原生消息与字宽核验_v1.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in result.items() if k != 'failures'})
    print('Failures', failures[:8])
    record(f'隔离原生字宽/消息解析核验完成：{len(measured)}字码、{parser_cases}消息；实际字宽超限{len(failures)}处。图形绘制关闭且线程选择器已隔离，未启动游戏；仍需按真实结果完成最终包。')
if __name__ == '__main__':
    main()
