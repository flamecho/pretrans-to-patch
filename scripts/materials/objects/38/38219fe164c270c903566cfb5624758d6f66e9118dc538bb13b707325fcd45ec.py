from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_71baaf8fed as _ptp_config
import hashlib
import json
import struct
from pathlib import Path
ROOT = Path(__file__).resolve().parent
KEYBOARD_OFFSET = 680776
KEYBOARD_SIZE = 80000
GROUP_SIZE = 1600
ROW_SIZE = 32
ROW_COUNT = 50
COLUMNS = 13
SELECTOR_OFFSET = 761716
SELECTOR_COUNT = 55
KEYBOARD_ORIGINAL_SHA256 = 'ed31bc0ef6c4244e7b4dedb7a62f8954a0cdf7e5ea3d44e4ee4fa2789d7696f4'
SELECTOR_ORIGINAL_SHA256 = 'be78f3cf04947b36b453042927cd2189b4b755f8e490d9024f23f8fb24e41c19'

def unique_characters(text: str) -> str:
    return ''.join(dict.fromkeys((char for char in text if not char.isspace())))
SURNAME_CHARACTERS = unique_characters(_ptp_config.value('text_data_def31e6850'))
GIVEN_CHARACTERS = unique_characters(_ptp_config.value('text_data_963511f64f'))
FEMININE_CHARACTERS = unique_characters(_ptp_config.value('text_data_72f4c22cc9'))
MASCULINE_CHARACTERS = unique_characters(_ptp_config.value('text_data_3d265f9afb'))
COMPOUND_SURNAME_CHARACTERS = unique_characters(_ptp_config.value('text_data_024ed7e0b5'))
CHINESE_GROUPS = (('姓', SURNAME_CHARACTERS), ('名', GIVEN_CHARACTERS), ('女', FEMININE_CHARACTERS), ('男', MASCULINE_CHARACTERS), ('复', COMPOUND_SURNAME_CHARACTERS))
PRIMARY_LABELS = ''.join((label for label, _ in CHINESE_GROUPS)) + '英数记'
PRESERVED_KEYBOARD_TEXTS = ('ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯ', 'ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏ', 'ＰＱＲＳＴＵＶＷＸＹＺ\u3000\u3000\u3000\u3000', 'ｐｑｒｓｔｕｖｗｘｙｚ\u3000\u3000\u3000\u3000', '０１２３４５６７８９\u3000\u3000\u3000\u3000\u3000', '、。，．・：；？！＼゜´｀¨￣', '＿ヽヾゝゞ〃仝々〆〇ー―‐／＼', '～｜…‥‘’“”（）〔〕〈〉《', '》＋－±×÷＝≠＜＞≦≧∞∴♂', '♀°′″℃￥＄￠￡％＃＆＊＠§', '☆★○●◎◇◆□■△▲▽▼※〒', '→←↑↓〓∈∋⊆⊇⊂⊃∪∩∧∨', '￢⇒⇔∀∃∠⊥⌒∂∇≡≒√∽∝', '∵∫∬Å‰♯♭♪†‡¶◯\u3000\u3000\u3000')
NAME_ENTRY_TEXTS = (PRIMARY_LABELS, *(text for _, text in CHINESE_GROUPS), *PRESERVED_KEYBOARD_TEXTS)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def encode_pairs(text: str, cmap: dict) -> bytes:
    output = bytearray()
    for char in text:
        if char not in cmap:
            raise ValueError(f'姓名键盘字符尚未纳入统一字位映射：{char}')
        pair = bytes(cmap[char][:2])
        if len(pair) != 2 or 0 in pair:
            raise ValueError(f'姓名键盘必须使用不含 NUL 的双字节字符：{char}')
        output.extend(pair)
    return bytes(output)

def original_group_rows(image: bytes, group: int) -> list[str]:
    rows = []
    base = KEYBOARD_OFFSET + GROUP_SIZE * group
    for row_index in range(ROW_COUNT):
        row = image[base + ROW_SIZE * row_index:base + ROW_SIZE * (row_index + 1)]
        if row[0] == 255:
            return rows
        text = row.split(b'\x00', 1)[0].decode('cp932')
        assert len(text.encode('cp932')) % 2 == 0
        rows.append(text)
    raise AssertionError(f'原姓名键盘组 {group} 缺少终止行')

def grouped_rows(text: str, columns: int=COLUMNS) -> list[str]:
    return [text[index:index + columns] for index in range(0, len(text), columns)]

def write_group(keyboard: bytearray, group: int, rows: list[str], cmap: dict) -> dict:
    assert 0 <= group < 50
    assert 0 < len(rows) < ROW_COUNT
    base = group * GROUP_SIZE
    for row_index, text in enumerate(rows):
        assert 0 < len(text) <= COLUMNS
        payload = encode_pairs(text, cmap)
        assert len(payload) <= ROW_SIZE - 2
        start = base + row_index * ROW_SIZE
        keyboard[start:start + len(payload)] = payload
    keyboard[base + len(rows) * ROW_SIZE] = 255
    return {'group': group, 'rows': len(rows), 'characters': sum((len(row) for row in rows)), 'max_columns': max(map(len, rows)), 'terminator_row': len(rows), 'text': ''.join(rows)}

def relocation_offsets(image: bytes) -> set[int]:
    assert image[:4] == b'\x7fELF'
    phoff = struct.unpack_from('<I', image, 28)[0]
    phentsize, phnum = struct.unpack_from('<HH', image, 42)
    result = set()
    load_segments = []
    for index in range(phnum):
        fields = struct.unpack_from('<8I', image, phoff + index * phentsize)
        kind, offset, address, _, length, _, _, _ = fields
        if kind == 1:
            load_segments.append((offset, address, length))
        if kind == 1879048352:
            assert length % 8 == 0
            for position in range(offset, offset + length, 8):
                relocation, info = struct.unpack_from('<II', image, position)
                offset_segment = info >> 8 & 255
                result.add(offset_segment << 32 | relocation)
    assert load_segments[0][0] == 256 and load_segments[0][1] == 0
    assert load_segments[0][2] >= KEYBOARD_OFFSET + KEYBOARD_SIZE - 256
    return result

def patch_keyboard(image: bytes, cmap: dict) -> tuple[bytes, dict]:
    """Patch only this title's name keyboard; return the ELF and audit data.

    Include NAME_ENTRY_TEXTS when collecting the complete glyph map, before
    baking the font or encoding any other resources. Map values may contain
    either two bytes or the existing [lead, trail, glyph_index] triples.
    """
    assert len(image) == 940401
    before_keyboard = image[KEYBOARD_OFFSET:KEYBOARD_OFFSET + KEYBOARD_SIZE]
    before_selector = image[SELECTOR_OFFSET:SELECTOR_OFFSET + SELECTOR_COUNT * 4]
    assert sha256(before_keyboard) == KEYBOARD_ORIGINAL_SHA256
    assert sha256(before_selector) == SELECTOR_ORIGINAL_SHA256
    protected_ranges_before = image[SELECTOR_OFFSET + SELECTOR_COUNT * 4:762536]
    preserved_rows = {group: original_group_rows(image, group) for group in (1, 2, 3)}
    assert tuple(preserved_rows[1] + preserved_rows[2] + preserved_rows[3]) == PRESERVED_KEYBOARD_TEXTS
    for text in PRESERVED_KEYBOARD_TEXTS:
        for char in text:
            assert encode_pairs(char, cmap) == char.encode('cp932'), ('原英数记字符字位不可被中文重用', char)
    keyboard = bytearray(KEYBOARD_SIZE)
    for group in range(50):
        keyboard[group * GROUP_SIZE] = 255
    groups = [write_group(keyboard, 0, [PRIMARY_LABELS], cmap)]
    for group in (1, 2, 3):
        groups.append(write_group(keyboard, group, grouped_rows(''.join(preserved_rows[group])), cmap))
    for group, (label, text) in enumerate(CHINESE_GROUPS, 4):
        item = write_group(keyboard, group, grouped_rows(text), cmap)
        item['label'] = label
        groups.append(item)
    selectors = [0] * SELECTOR_COUNT
    for column in range(len(CHINESE_GROUPS)):
        selectors[column] = 4 + column
    for column, group in enumerate((1, 2, 3), len(CHINESE_GROUPS)):
        selectors[column] = group
    selector_payload = struct.pack(f'<{SELECTOR_COUNT}I', *selectors)
    patches = {161992: (2409889804, 268435541, 'skip Japanese range generation'), 161996: (2409955336, 0, 'branch delay slot'), 164376: (475392, 872939542, 'cursor horizontal factor 22'), 164380: (15220769, 15204376, 'cursor horizontal multiply'), 164388: (15212577, 8210, 'cursor horizontal result'), 164404: (14950433, 0, 'remove old horizontal addition'), 164392: (409856, 872939542, 'cursor vertical factor 22'), 164396: (13123617, 13107224, 'cursor vertical multiply'), 164400: (13123617, 0, 'remove old vertical addition'), 164408: (13119521, 12306, 'cursor vertical result'), 164416: (616956002, 616956000, 'cursor row origin 96'), 164640: (873791586, 873791584, 'text row origin 96'), 164876: (872939539, 872939542, 'candidate text size 22'), 164888: (640745491, 640745494, 'text horizontal step 22'), 164928: (649396243, 649396246, 'text vertical step 22'), 166372: (679739407, 679739405, 'right cursor limit 13'), 166384: (872677390, 872677388, 'right cursor clamp 12'), 166416: (679804942, 679804940, 'right wrap threshold 12'), 166460: (707002383, 707002381, 'right search limit 13'), 166568: (872742927, 872742925, 'left wrap column bound 13'), 166584: (707002383, 707002381, 'left search limit 13'), 167784: (692387855, 692387853, 'candidate availability column bound 13')}
    relocations = relocation_offsets(image)
    data_virtual_start = KEYBOARD_OFFSET - 256
    data_virtual_end = KEYBOARD_OFFSET + KEYBOARD_SIZE - 256
    selector_virtual_start = SELECTOR_OFFSET - 256
    selector_virtual_end = SELECTOR_OFFSET + SELECTOR_COUNT * 4 - 256
    assert not any((data_virtual_start <= position < data_virtual_end or selector_virtual_start <= position < selector_virtual_end for position in relocations)), 'Keyboard table data overlaps a PSP relocation'
    output = bytearray(image)
    patch_report = []
    for address, (old_word, new_word, purpose) in patches.items():
        position = address + 256
        actual = struct.unpack_from('<I', image, position)[0]
        assert actual == old_word, (hex(address), hex(actual), hex(old_word))
        assert address not in relocations, f'Code patch overlaps PSP relocation: {address:X}'
        struct.pack_into('<I', output, position, new_word)
        patch_report.append({'virtual_address': address, 'file_offset': position, 'original_word': f'{old_word:08x}', 'patched_word': f'{new_word:08x}', 'purpose': purpose, 'has_psp_relocation': False})
    assert 161992 + 4 + 85 * 4 == 162336
    output[KEYBOARD_OFFSET:KEYBOARD_OFFSET + KEYBOARD_SIZE] = keyboard
    output[SELECTOR_OFFSET:SELECTOR_OFFSET + len(selector_payload)] = selector_payload
    assert output[SELECTOR_OFFSET + SELECTOR_COUNT * 4:762536] == protected_ranges_before
    assert len(output) == len(image)
    report = {'date': '2026-12-02', 'scope': 'Chinese name keyboard only; default-name templates are patched separately', 'input_elf_sha256': sha256(image), 'output_elf_sha256': sha256(output), 'keyboard_file_offset': KEYBOARD_OFFSET, 'keyboard_bytes': KEYBOARD_SIZE, 'keyboard_original_sha256': sha256(before_keyboard), 'keyboard_patched_sha256': sha256(keyboard), 'group_bytes': GROUP_SIZE, 'row_bytes': ROW_SIZE, 'rows_per_group': ROW_COUNT, 'visible_columns': COLUMNS, 'selection_table_file_offset': SELECTOR_OFFSET, 'selection_table_entries': SELECTOR_COUNT, 'selection_stride': 15, 'selectors': selectors, 'groups': groups, 'unused_groups': list(range(4 + len(CHINESE_GROUPS), 50)), 'unused_groups_first_byte_ff': True, 'unique_chinese_candidates': len(set(''.join((text for _, text in CHINESE_GROUPS)))), 'preserved_english_numeric_symbol_characters': len(''.join(PRESERVED_KEYBOARD_TEXTS)), 'text_and_cursor_horizontal_step': 22, 'text_and_cursor_vertical_step': 22, 'text_and_cursor_first_row_y': 96, 'existing_primary_extra_gap_every_five_columns': 8, 'code_patches': patch_report, 'all_code_patch_sites_have_no_psp_relocation': True, 'keyboard_and_selection_table_have_no_psp_relocation': True, 'name_length_limit_bytes_unchanged': 10, 'runtime_tested': False}
    return (bytes(output), report)

def main() -> None:
    from collections import defaultdict
    from build_static import collect_mapping
    prepared = json.loads((ROOT / 'translations_prepared.json').read_text(encoding='utf-8'))
    translations = defaultdict(dict)
    for row in prepared:
        if row['opcode'] >= 77 and row['target'] is not None:
            translations[row['file']][row['offset']] = row['target']
    inventory = json.loads((ROOT / 'eboot_text_inventory.json').read_text(encoding='utf-8'))
    eboot_rows = json.loads((ROOT / 'eboot_translations.json').read_text(encoding='utf-8'))
    extra = [item['source'] for item in inventory]
    extra += [item['target'] for item in eboot_rows if item.get('target') is not None]
    extra += list(NAME_ENTRY_TEXTS)
    cmap, reserved, fresh = collect_mapping(translations, extra)
    output, report = patch_keyboard((ROOT / 'EBOOT.ELF').read_bytes(), cmap)
    report['dry_run_mapping'] = {'mapped_characters': len(cmap), 'reserved_native_pairs': len(reserved), 'new_chinese_glyphs': len(fresh)}
    reverse = {bytes(pair): char for char, pair in cmap.items()}
    for entry in report['groups']:
        group = entry['group']
        texts = []
        for row_index in range(ROW_COUNT):
            position = KEYBOARD_OFFSET + group * GROUP_SIZE + row_index * ROW_SIZE
            row = output[position:position + ROW_SIZE]
            if row[0] == 255:
                assert row_index == entry['terminator_row']
                break
            end = row.index(0)
            assert end % 2 == 0 and 0 < end <= COLUMNS * 2
            text = ''.join((reverse[row[index:index + 2]] for index in range(0, end, 2)))
            texts.append(text)
        assert ''.join(texts) == entry['text']
    for group in report['unused_groups']:
        assert output[KEYBOARD_OFFSET + group * GROUP_SIZE] == 255
    allowed_offsets = set(range(KEYBOARD_OFFSET, KEYBOARD_OFFSET + KEYBOARD_SIZE))
    allowed_offsets.update(range(SELECTOR_OFFSET, SELECTOR_OFFSET + SELECTOR_COUNT * 4))
    for patch in report['code_patches']:
        allowed_offsets.update(range(patch['file_offset'], patch['file_offset'] + 4))
    original = (ROOT / 'EBOOT.ELF').read_bytes()
    assert all((before == after or position in allowed_offsets for position, (before, after) in enumerate(zip(original, output))))
    report['no_bytes_changed_outside_keyboard_tables_and_name_function_patches'] = True
    horizontal_checks = 0
    vertical_checks = 0
    for group in (0, 1, 4, 8):
        for column in range(COLUMNS):
            for row in range(5):
                registers = {4: group, 6: row, 7: column}
                lo = 0
                for address in range(164376, 164412, 4):
                    word = struct.unpack_from('<I', output, address + 256)[0]
                    opcode = word >> 26
                    rs = word >> 21 & 31
                    rt = word >> 16 & 31
                    rd = word >> 11 & 31
                    immediate = word & 65535
                    function = word & 63
                    if not word:
                        continue
                    if opcode == 13:
                        registers[rt] = registers.get(rs, 0) | immediate
                    elif opcode == 0 and function == 24:
                        lo = registers.get(rs, 0) * registers.get(rt, 0)
                    elif opcode == 0 and function == 18:
                        registers[rd] = lo
                    elif opcode == 0 and function == 37:
                        registers[rd] = registers.get(rs, 0) | registers.get(rt, 0)
                    else:
                        raise AssertionError(f'Unexpected cursor arithmetic: {word:08X}')
                assert registers[4] == column * 22
                assert registers[6] == row * 22
                assert registers[9] == group
                horizontal_checks += 1
                vertical_checks += 1
    report['cursor_arithmetic_cases_verified'] = horizontal_checks
    report['cursor_vertical_arithmetic_cases_verified'] = vertical_checks
    report['independent_candidate_readback'] = 'PASS'
    audit_dir = ROOT / 'audit_resource_consumer_20261202'
    audit_dir.mkdir(exist_ok=True)
    (audit_dir / 'name_keyboard_patch_dry_run.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'interface': 'patch_keyboard(image, cmap) -> (patched_bytes, audit_dict)', 'unique_chinese_candidates': report['unique_chinese_candidates'], 'groups_used': len(report['groups']), 'unused_groups': report['unused_groups'], 'dry_run_mapping': report['dry_run_mapping'], 'independent_candidate_readback': report['independent_candidate_readback'], 'audit_report': str(audit_dir / 'name_keyboard_patch_dry_run.json')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
