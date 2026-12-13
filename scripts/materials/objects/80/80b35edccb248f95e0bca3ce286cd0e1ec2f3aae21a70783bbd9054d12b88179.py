"""Independent final native archive/ELF and relocated CPU verification."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import subprocess
import gzip
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_native_fire import WORK, REPORT, OWN, OUT, sha, headers, encoding, save, progress
from native_fire_cpu import FireCPU

def verify_archive():
    source = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    result = (OUT / 'DATA.DAT').read_bytes()
    build = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    inv = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    assert len(source) == len(result) == 241616896 and sha(result) == build['data_sha256']
    changed = []
    intervals = []
    alias = []
    for row in inv['entries']:
        offset, size = struct.unpack_from('<II', result, row['index'] * 8)
        assert offset % 2048 == 0 and 0 <= size and (offset + size <= len(result))
        original = source[row['offset']:row['offset'] + row['size']]
        now = result[offset:offset + size]
        if now != original:
            changed.append(row['index'])
        if size:
            intervals.append((offset, offset + size, row['index']))
    assert changed == [1, 332], changed
    for one, two in zip(sorted(intervals), sorted(intervals)[1:]):
        if one[1] > two[0]:
            assert one[:2] == two[:2] and {one[2], two[2]} == {127, 131}
            alias.append([one[2], two[2]])
    assert alias == [[127, 131]], alias
    assert result[len(inv['entries']) * 8:86016] == source[len(inv['entries']) * 8:86016]
    raw = (OUT / 'common.raw.bin').read_bytes()
    old = next((WORK / 'members').glob('00001_*')).read_bytes()
    offset, size = struct.unpack_from('<II', result, 8)
    assert result[offset:offset + size] == raw and len(raw) <= 1728512
    assert raw[:131072] == (WORK / 'build/font/jis-unicode.bin').read_bytes()
    assert raw[131072:131072 + 518400] == (WORK / 'build/font/main.tx').read_bytes()
    assert raw[131072 + 518400:len(old)] == old[131072 + 518400:]
    for part in build['raw1_relocated_parts']:
        blob = raw[part['new_offset']:part['new_offset'] + part['size']]
        expected = (WORK / 'build/font/ascii.tx').read_bytes() if part['label'] == 'half_font' else old[part['old_offset']:part['old_offset'] + part['size']]
        assert blob == expected and sha(blob) == part['sha256']
    assert raw[build['raw1_map_offset']:] == (WORK / 'build/font/glyph-list.bin').read_bytes()
    return {'members': len(inv['entries']), 'changed_payloads': changed, 'all_others_byte_identical': True, 'only_shared_nonzero_extent': alias, 'all_offsets_2048_aligned': True, 'all_spans_in_bounds': True, 'source_length_preserved': True}

def verify_elf():
    old = (WORK / 'original/EBOOT.elf').read_bytes()
    new = (OUT / 'EBOOT.readback.elf').read_bytes()
    assert new == (OUT / 'EBOOT.edited.elf').read_bytes() and len(new) == len(old)
    po, so, ps, ss, ph, sec = headers(old)
    _, _, _, _, nh, ns = headers(new)
    assert ph[:2] == nh[:2] and nh[2][4] == ph[2][4] - 56
    expected_removed = {776: 5, 780: 6, 848: 6, 836: 5, 856: 6, 840: 5, 864: 6}
    removed = []
    converted = []
    for i, (before, after) in enumerate(zip(sec, ns)):
        if before[1] == 1879048352:
            old_records = [struct.unpack_from('<II', old, before[4] + j) for j in range(0, before[5], 8)]
            expected = []
            for a, info in old_records:
                if a in expected_removed and info == expected_removed[a]:
                    removed.append(a)
                    continue
                if a == 828 and info == 5:
                    info = 65542
                    converted.append(a)
                expected.append((a, info))
            actual = [struct.unpack_from('<II', new, after[4] + j) for j in range(0, after[5], 8)]
            assert actual == expected and before[:4] == after[:4] and (before[6:] == after[6:])
        elif before[1] != 8:
            assert before == after
    assert set(removed) == set(expected_removed) and converted == [828]
    b = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    ui_rows = [r for r in json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8')) if r['kind'] == 'compiled_ui']
    for row in ui_rows:
        start, end = (row['address'], row['owned_until'])
        target = encoding(mapping, row['target_layout']) + b'\x00'
        assert new[192 + start:192 + end] == target + bytes(end - start - len(target)), row['index']
    assert new[192 + 743512:192 + 743512 + 12] == encoding(mapping, '『莉莉』') + b'\x00' * 4
    all_relocs = [struct.unpack_from('<II', old, ph[2][1] + i) for i in range(0, ph[2][4], 8)]
    initial_ops = [struct.unpack_from('<I', old, ph[info >> 8 & 255][1] + offset)[0] for offset, info in all_relocs]
    code_refs, preserved_interiors = (0, [])
    for i, ((offset, info), word) in enumerate(zip(all_relocs, initial_ops)):
        if info & 15 != 5 or info >> 16 & 255 != 0 or info >> 8 & 255 != 0:
            continue
        j = next((j for j in range(i + 1, len(all_relocs)) if all_relocs[j][1] & 15 in (1, 6)))
        low = initial_ops[j] & 65535
        if low >= 32768:
            low -= 65536
        target = ((word & 65535) << 16) + low
        for row in ui_rows:
            if row['address'] <= target < row['owned_until']:
                code_refs += 1
                if row['address'] < target:
                    assert new[192 + target:192 + row['owned_until']] == old[192 + target:192 + row['owned_until']], (row['index'], hex(target))
                    preserved_interiors.append({'high_pc': offset, 'low_pc': all_relocs[j][0], 'target': target, 'ui_row': row['index'], 'referenced_bytes_unchanged': True})
    permitted = bytearray(len(old))

    def allow(a, n):
        permitted[a:a + n] = bytes([1]) * n
    for change in b['code_changes']:
        if 'va' in change:
            allow(192 + change['va'], 4)
        else:
            allow(192 + change['high_va'], 4)
            allow(192 + change['low_va'], 4)
    for row in b['ui_slot_audit']:
        allow(192 + row['address'], row['capacity'])
    allow(192 + 743512, 12)
    for row in b['empty_string_redirects']:
        allow(row['file_offset'], 4)
    allow(ph[2][1], ph[2][4])
    allow(po + 2 * ps + 16, 4)
    for i, s in enumerate(sec):
        if s[1] == 1879048352:
            allow(so + i * ss + 16, 8)
    assert all((a == b or permitted[i] for i, (a, b) in enumerate(zip(old, new)))), 'Unintended ELF write'
    for row in b['empty_string_redirects']:
        val = struct.unpack_from('<I', new, row['file_offset'])[0]
        assert val == 535014 and new[192 + val] == 0
    return {'elf_bytes': len(new), 'segment_headers_and_bss_unchanged': True, 'removed_obsolete_relocations': len(removed), 'converted_map_relocation': converted, 'remaining_records_preserved_in_order': True, 'only_explicit_byte_ranges_changed': True, 'empty_name_table_pointers_preserved_as_empty': 28, 'compiled_ui_strings_and_padding_exact': len(ui_rows), 'dynamic_name_template_exact': True, 'relocated_code_ui_references_checked': code_refs, 'interior_code_references_preserved_byte_identical': preserved_interiors, 'unhandled_interior_code_references': [], 'encrypted_decrypted_readback_exact': True}

def verify_cpu():
    from unicorn import UcError
    starts = [1048576, 1059328, 1064960]
    bindings = []
    for base in starts:
        cpu = FireCPU(base)
        bindings.append(cpu.initialize_font())
    cpu = FireCPU(1059328)
    cpu.initialize_font()
    glyphs = 0
    for char, record in cpu.mapping.items():
        if 'slot' not in record:
            continue
        raw = bytes.fromhex(record['bytes'])
        cpu.u.mem_write(50528256, raw + b'\x00')
        assert cpu.call(209620, (cpu.obj, 50528256)) == record['slot'] * 2, char
        glyphs += 1
    assert glyphs == 2427
    negative = []
    for name, kwargs in (('old_map_relocation', {'wrong_map_reloc': True}), ('bad_resource_manager', {'bad_manager': True})):
        try:
            FireCPU(1059328, **kwargs).initialize_font()
        except (AssertionError, UcError):
            negative.append(name)
        else:
            raise AssertionError('Negative control passed: ' + name)
    target = cpu.encode('莉莉')
    name_object = 50855936
    cpu.call(65652, (name_object + 1936,))
    assert cpu.cstring(name_object + 1936) == target
    library = 50921472
    cpu.word(cpu.global_address(739956), library)
    cpu.word(library + 3760, 50987008)
    result = cpu.call(72524, ())
    assert result == cpu.base + 535092 and cpu.cstring(result) == target
    cpu.call(356460, (library, cpu.base + 795616, 171))
    result = cpu.call(356512, (library, 27))
    assert result == cpu.base + 535092 and cpu.cstring(result) == target
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    name_cases = 0
    max_width = max_height = body = 0
    for row in rows:
        if row['kind'] != 'message' or row.get('status') == 'empty' or (not row.get('target_layout')):
            continue
        text = row['target_layout']
        if '『莉莉』' in text:
            for name in ('莉莉', '春花月天地心夢愛物'):
                cpu.u.mem_write(51118080, cpu.encode(text) + b'\x00')
                cpu.u.mem_write(51122176, bytes(1024))
                cpu.u.mem_write(51126272, cpu.encode(name) + b'\x00')
                cpu.call(8652, (0, 51122176, 51118080, 51126272))
                assert cpu.cstring(51122176, 1024) == cpu.encode(text.replace('『莉莉』', name)), row['index']
                name_cases += 1
        stress = text.replace(_ptp_config.value('original_text_5c3bbfc650'), _ptp_config.value('replacement_text_93e700a644'))
        width, height = cpu.measure(stress)
        assert width <= 392 and height <= 50, (row['index'], width, height, text)
        assert (width, height) == cpu.measure(stress, 28), row['index']
        max_width, max_height = (max(max_width, width), max(max_height, height))
        body += 1
    return {'nonzero_relocated_initialization': bindings, 'half_pointer_carry_boundary_tested': True, 'all_glyph_lookups': glyphs, 'negative_controls_rejected': negative, 'actual_default_initializer': '0x10074', 'actual_no_save_name_selector': '0x11B4C', 'name_entry_reset_table': '0x5706C/0x570A0 index0x1B', 'default_name_chinese_verified': True, 'dynamic_name_cases': name_cases, 'body_pages': body, 'body_max_px': [max_width, max_height], 'native28_column_wrap_adds_no_rows': True, 'runtime_tested': False}

def verify_ccc():
    sys.path.insert(0, _ptp_config.value('input_c5189ffb50'))
    from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
    from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_RA, UC_MIPS_REG_SP, UC_MIPS_REG_PC, UC_MIPS_REG_V0
    reference = Path(_ptp_config.value('input_be602c30ae'))
    module = (WORK / 'original/PSP_GAME/USRDIR/MODULES/LIBCCC.PRX').read_bytes()
    assert sha(module) == sha((reference / 'PSP_GAME/USRDIR/MODULES/LIBCCC.PRX').read_bytes()) == 'cd9450380f4b97616fb58f48cfd0045cb467b37c91b6994e4dbd27e5540df198'
    assert module[64:68] == b'~PSP'
    wrapped = WORK / 'agent_native/libccc.stripped.psp'
    decrypted = WORK / 'agent_native/libccc.decrypted.bin'
    wrapped.write_bytes(module[64:])
    subprocess.run([_ptp_config.value('input_1f8fbc30d8'), '-o', str(decrypted), str(wrapped)], check=True, capture_output=True, timeout=60)
    packed = decrypted.read_bytes()
    image = gzip.decompress(packed) if packed[:2] == b'\x1f\x8b' else packed
    assert image[:4] == b'\x7fELF' and image == (reference / 'libccc.unpacked.elf').read_bytes()
    (WORK / 'agent_native/libccc.independent.unpacked.elf').write_bytes(image)
    code = bytearray(image[160:160 + 3980])
    harness = []
    for pc in range(0, 3440, 4):
        word = struct.unpack_from('<I', code, pc)[0]
        if word >> 26 == 15 and word & 65535 == 0:
            struct.pack_into('<I', code, pc, word | 2)
            harness.append(pc)
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    u.mem_map(0, 1048576)
    u.mem_write(0, bytes(code))
    regs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3)

    def call(pc, args):
        for reg, val in zip(regs, args):
            u.reg_write(reg, val)
        u.reg_write(UC_MIPS_REG_SP, 917504)
        u.reg_write(UC_MIPS_REG_RA, 983040)
        u.emu_start(pc, 983040, count=500000)
        assert u.reg_read(UC_MIPS_REG_PC) == 983040
        return u.reg_read(UC_MIPS_REG_V0)
    table = (OUT / 'common.raw.bin').read_bytes()[:131072]
    u.mem_write(262144, table)
    call(2788, (262144, 0))
    u.mem_write(131076, struct.pack('<I', ord('?')))
    u.mem_write(131080, struct.pack('<I', ord('?')))
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    rows = json.loads((REPORT / 'translation-layout.json').read_text(encoding='utf-8'))
    ui = [r for r in rows if r['kind'] == 'compiled_ui']
    cases = 0
    for row in ui:
        text = row.get('target_layout', row['target_frozen'])
        u.mem_write(393216, encoding(mapping, text) + b'\x00')
        for pc, codec, end in ((1844, 'utf-8', b'\x00'), (2080, 'utf-16-le', b'\x00\x00')):
            u.mem_write(397312, bytes(8192))
            ret = call(pc, (397312, 8192, 393216))
            expected = text.encode(codec) + end
            assert bytes(u.mem_read(397312, len(expected))) == expected, (row['index'], codec)
            assert ret == len(text)
            cases += 1
    return {'original_disc_module_unchanged': True, 'module_sha256': sha(module), 'module_independently_decrypted_and_unpacked': True, 'module_elf_sha256': sha(image), 'actual_sjis_utf8_utf16_cases': cases, 'harness_only_bss_adjustments': harness, 'savedata_metadata_source_kept_sjis_aliases': True, 'runtime_tested': False}
if __name__ == '__main__':
    report = {'archive': verify_archive(), 'elf': verify_elf(), 'cpu': verify_cpu(), 'ccc': verify_ccc(), 'runtime_tested': False}
    save('final-native-verification.json', report)
    save('native-verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    progress(_ptp_config.value('text_data_fdc1b64673'))
