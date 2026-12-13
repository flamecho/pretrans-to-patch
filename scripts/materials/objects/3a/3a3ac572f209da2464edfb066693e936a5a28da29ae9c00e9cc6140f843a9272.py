"""Translate proved native PSP utility fields and retain the ELF relocation set."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import struct
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_V0
from unicorn.mips_const import UC_MIPS_REG_0
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
WORK = Path(__file__).resolve().parent
TITLE = '玩具箱之国的爱丽丝'
TRANSLATIONS = _ptp_config.value('text_mapping_526be42b3a')

def bounded_utf8_copy_code():
    return struct.pack('<14I', 8411169, 278921226, 614858751, 278921223, 2429026304, 285212677, 2693267456, 612630529, 616955905, 268500985, 614858751, 2692743168, 65011720, 9113635)

def cpu_check(code):
    checks = []
    for base in (142606336, 142704640):
        for text, size in [('系统数据：爱丽丝', 128), ('中文', 7), ('中文', 1), ('abc', 0), ('', 8), ('A中B', 128)]:
            uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
            uc.mem_map(base, 65536)
            pc, source, dest, stop = (base + 4096, base + 12288, base + 16384, base + 8192)
            uc.mem_write(pc, code)
            encoded = text.encode('utf-8')
            uc.mem_write(source, encoded + b'\x00')
            uc.mem_write(dest, b'\xa5' * 256)
            for reg, value in [(UC_MIPS_REG_A0, dest), (UC_MIPS_REG_A1, size), (UC_MIPS_REG_A2, source), (UC_MIPS_REG_RA, stop), (UC_MIPS_REG_SP, base + 61440)]:
                uc.reg_write(reg, value)
            uc.emu_start(pc, stop, count=10000)
            expected = encoded[:max(0, size - 1)]
            if size:
                assert bytes(uc.mem_read(dest, len(expected) + 1)) == expected + b'\x00'
            else:
                assert bytes(uc.mem_read(dest, 16)) == b'\xa5' * 16
            assert uc.reg_read(UC_MIPS_REG_V0) == len(expected)
            checks.append({'base': hex(base), 'input': text, 'capacity': size, 'output_bytes': len(expected), 'pass': True})
    return checks

def set_utility_language(data, result, relocation_addresses):
    """Change only the common.language field of zero-initialized parameters.

    Both original stores write zero. The button preference remains zero from
    each memset (savedata: constructor/reset at 15CDC/15DD8). $at is assembler
    scratch, and no instruction consumes its old value in these call blocks.
    """
    pairs = [(76196, 76204), (78812, 78820), (82304, 82312), (82488, 82496), (82732, 82740), (83304, 83312), (83500, 83508), (85208, 85216), (85484, 85492), (87808, 87816), (88084, 88092), (88408, 88416), (94064, 94076), (94276, 94288), (94540, 94552), (95164, 95176), (95428, 95440), (95996, 96008), (96208, 96220), (96680, 96692), (96992, 97004), (89136, 89144)]
    cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    evidence = []
    for first, second in pairs:
        a, b = [struct.unpack_from('<I', data, pc + 192)[0] for pc in (first, second)]
        assert a >> 26 == b >> 26 == 43 and a >> 16 & 31 == b >> 16 & 31 == 0
        assert a >> 21 & 31 == b >> 21 & 31
        assert (a & 65535) + 4 == b & 65535
        assert first not in relocation_addresses and second not in relocation_addresses
        assert not any(('$at' in i.op_str for i in cs.disasm(data[first + 196:second + 192 + 164], first + 4)))
        if first != 89136:
            prior = list(cs.disasm(data[first + 192 - 96:first + 192], first - 96))
            assert any((i.mnemonic == 'jal' and i.op_str in ('0xcbf48', '0x22c2a8') for i in prior)), hex(first)
        struct.pack_into('<I', result, first + 192, 872480779)
        struct.pack_into('<I', result, second + 192, a | 1 << 16)
        old_code = data[first + 192:second + 196]
        new_code = bytes(result[first + 192:second + 196])
        checks = []
        for base in (142606336, 142704640):
            captures = []
            for code in (old_code, new_code):
                uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
                uc.mem_map(base, 65536)
                pc, obj, pointer = (base + 4096, base + 16384, base + 32768)
                uc.mem_write(pc, code)
                for r in range(1, 32):
                    uc.reg_write(UC_MIPS_REG_0 + r, obj)
                uc.reg_write(UC_MIPS_REG_A0, pointer if a >> 21 & 31 == 4 else obj)
                uc.mem_write(obj + 28, struct.pack('<I', pointer))
                uc.emu_start(pc, pc + len(code), count=20)
                captures.append((bytearray(uc.mem_read(obj, 8192)), bytearray(uc.mem_read(pointer, 4096)), [uc.reg_read(UC_MIPS_REG_0 + r) for r in range(2, 32)]))
            old, new = captures
            buffer_id = 1 if a >> 21 & 31 == 4 else 0
            offset = a & 65535
            assert struct.unpack_from('<I', new[buffer_id], offset)[0] == 11
            new[buffer_id][offset:offset + 4] = b'\x00' * 4
            assert old == new, hex(first)
            checks.append({'base': hex(base), 'only_language_field_changed': True})
        evidence.append({'first_pc': hex(first), 'second_pc': hex(second), 'language': 11, 'button_preference': 0, 'cpu_checks': checks})
    return evidence

def adjust_font_capacity(data, result, relocation_addresses):
    sizes = {p.name: p.stat().st_size for p in (WORK / 'translated_native/font').glob('*.PGF')}
    assert len(sizes) == 4
    maximum = max(sizes.values())
    capacity = (maximum + 65535) // 65536 * 65536
    assert 2097152 < capacity <= 2359296
    sites = [(3752, 1006895136, UC_MIPS_REG_A0, 829608), (5252, 1007026208, UC_MIPS_REG_A2, 21304)]
    evidence = []
    for pc, expected, argument, callee in sites:
        assert struct.unpack_from('<I', data, pc + 192)[0] == expected
        assert pc not in relocation_addresses
        new = expected & 4294901760 | capacity >> 16
        struct.pack_into('<I', result, pc + 192, new)
        for base in [142606336, 142704640]:
            uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
            uc.mem_map(base, 4194304)
            code = bytearray(result[192:2972600])
            struct.pack_into('<I', code, pc - 4, 201326592 | base + callee >> 2 & 67108863)
            uc.mem_write(base, bytes(code))
            seen = []

            def stop_at_callee(engine, address, size, unused):
                if address == base + callee:
                    seen.append(engine.reg_read(argument))
                    engine.emu_stop()
            uc.hook_add(UC_HOOK_CODE, stop_at_callee)
            uc.emu_start(base + pc - 4, base + pc + 4, count=20)
            assert seen == [capacity], (hex(pc), hex(base), seen)
            evidence.append({'pc': hex(pc), 'base': hex(base), 'callee': hex(callee), 'capacity_argument': seen[0]})
    return {'source_capacity': 2097152, 'target_capacity': capacity, 'extra_heap_bytes': capacity - 2097152, 'font_file_bytes': sizes, 'maximum_font_bytes': maximum, 'headroom': capacity - maximum, 'allocation_pc': '0xEA8', 'advertised_capacity_pc': '0x1484', 'guard_pc': '0xB5F64..0xB5F8C', 'shared_buffer': '0x2C2424', 'allocation_and_reader_guard_are_both_updated': True, 'cpu_checks': evidence}

def main():
    source = WORK / 'EBOOT.analysis.elf'
    data = source.read_bytes()
    result = bytearray(data)
    inventory = json.loads((WORK / 'text_audit/eboot_jp_narrow.json').read_text(encoding='utf-8'))
    ledger = []
    for row in inventory:
        if row['offset'] < 2281280:
            continue
        assert row['source'] in TRANSLATIONS, row
        old = row['source'].encode(row['encoding'])
        target = TRANSLATIONS[row['source']]
        new = target.encode('utf-8')
        offset = row['offset']
        assert data[offset:offset + len(old) + 1] == old + b'\x00'
        assert len(new) <= len(old), (row['source'], target, len(old), len(new))
        result[offset:offset + len(old)] = new.ljust(len(old), b'\x00')
        ledger.append({**row, 'translation': target, 'target_encoding': 'utf-8', 'old_bytes': len(old), 'new_bytes': len(new), 'provenance': 'current_model_direct_translation', 'translation_api_called': False})
    code = bounded_utf8_copy_code()
    begin, end = (1520664, 1520664 + len(code))
    relocations = []
    relocation_addresses = set()
    shoff = struct.unpack_from('<I', data, 32)[0]
    shsize, shnum = struct.unpack_from('<HH', data, 46)
    phoff = struct.unpack_from('<I', data, 28)[0]
    phsize, phnum = struct.unpack_from('<HH', data, 42)
    segments = [struct.unpack_from('<8I', data, phoff + i * phsize) for i in range(phnum)]
    for i in range(shnum):
        sh = struct.unpack_from('<IIIIIIIIII', data, shoff + i * shsize)
        if sh[1] in (9, 1879048352):
            payload = data[sh[4]:sh[4] + sh[5]]
            for offset in range(0, len(payload), 8):
                at, info = struct.unpack_from('<II', payload, offset)
                assert sh[1] == 1879048352, ('Unexpected relocation encoding', sh[1])
                offset_segment = info >> 8 & 255
                assert offset_segment < len(segments)
                address = segments[offset_segment][2] + at
                relocation_addresses.add(address)
                assert not begin <= address < end, ('Relocation overlaps new copy code', hex(address), hex(info))
            relocations.append({'section': i, 'offset': sh[4], 'size': sh[5], 'sha256': hashlib.sha256(payload).hexdigest()})
    assert data[begin + 192:begin + 192 + 4] == struct.pack('<I', 666763200)
    result[begin + 192:end + 192] = code
    language = set_utility_language(data, result, relocation_addresses)
    font_capacity = adjust_font_capacity(data, result, relocation_addresses)
    instruction = 201326592 | begin >> 2
    callers = [at - 192 for at in range(192, 2277312, 4) if struct.unpack_from('<I', data, at)[0] == instruction]
    assert len(callers) == 24 and all((73728 <= at <= 98304 for at in callers))
    for row in ledger:
        actual = bytes(result[row['offset']:]).split(b'\x00', 1)[0].decode('utf-8')
        assert actual == row['translation']
    for r in relocations:
        assert hashlib.sha256(result[r['offset']:r['offset'] + r['size']]).hexdigest() == r['sha256']
    assert len(result) == len(data)
    target = WORK / 'native_ui_translated.elf'
    target.write_bytes(result)
    evidence = {'source_sha256': hashlib.sha256(data).hexdigest(), 'target_sha256': hashlib.sha256(result).hexdigest(), 'native_strings': ledger, 'utility_decoder_copy_address': hex(begin), 'code_bytes': len(code), 'callers': [hex(at) for at in callers], 'all_relocation_sections_unchanged': relocations, 'copy_cpu_checks': cpu_check(code), 'elf_size_unchanged': True, 'native_utility_language_pending': False, 'utility_language_changes': language, 'font_buffer_capacity': font_capacity, 'runtime_tested': False}
    (WORK / 'text_audit/native_ui_build.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print({'native_strings': len(ledger), 'copy_cpu_checks': len(evidence['copy_cpu_checks']), 'target': str(target)})
if __name__ == '__main__':
    main()
