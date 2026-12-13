"""Independently read back the Tsukikage LayeredFS release candidate."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
import zipfile
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'dist/pretrans-extractor-v1.6.0/scripts'))
import build_tsukikage_patch as builder
from _lib.himehibi_disasm import disasm
from _lib.himehibi_lsdarc import read_index

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def unpack_archive(index_blob: bytes, archive_blob: bytes):
    assert index_blob[:12] == b'LSDARC V.100'
    count, = struct.unpack_from('<I', index_blob, 12)
    cursor = 16
    entries = []
    for index in range(count):
        packed, offset, unpacked_size, size = struct.unpack_from('<IIII', index_blob, cursor)
        cursor += 16
        stop = index_blob.index(0, cursor)
        name = index_blob[cursor:stop].decode('cp932')
        cursor = stop + 1
        entries.append({'idx': index, 'isp': packed, 'off': offset, 'usz': unpacked_size, 'sz': size, 'name': name})
    assert cursor <= len(index_blob)
    output = {}
    for entry in entries:
        blob = archive_blob[entry['off']:entry['off'] + entry['sz']]
        assert len(blob) == entry['sz']
        output[entry['name']] = blob[:entry['usz']]
    return (entries, output)

def encode_target(text: str, aliases: dict[str, bytes]):
    output = bytearray()
    cursor = 0
    while cursor < len(text):
        if text.startswith('\\n', cursor) or text.startswith('\\c', cursor):
            output.extend(text[cursor:cursor + 2].encode('cp932'))
            cursor += 2
        elif text.startswith('%s', cursor):
            output.extend(b'%s')
            cursor += 2
        else:
            char = text[cursor]
            output.extend(aliases[char] if char in aliases else char.encode('cp932'))
            cursor += 1
    return bytes(output)

def display_width(text: str):
    width = 0.0
    cursor = 0
    while cursor < len(text):
        if text.startswith(('@r', '@0'), cursor):
            cursor += 2
        elif text.startswith('%s', cursor):
            width += 2.0
            cursor += 2
        else:
            width += 0.5 if text[cursor].isascii() else 1.0
            cursor += 1
    return width

def parse_ips(patch: bytes):
    assert patch.startswith(b'PATCH') and patch.endswith(b'EOF')
    records = {}
    cursor = 5
    previous_end = 0
    while cursor < len(patch) - 3:
        address = int.from_bytes(patch[cursor:cursor + 3], 'big') - 256
        size = int.from_bytes(patch[cursor + 3:cursor + 5], 'big')
        cursor += 5
        assert size and address >= previous_end
        payload = patch[cursor:cursor + size]
        assert len(payload) == size
        records[address] = payload
        cursor += size
        previous_end = address + size
    assert cursor == len(patch) - 3
    return records

def verify(work: Path, database: Path, package: Path, report_path: Path):
    assert package.is_file()
    counts = Counter()
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names))
        files = {name: archive.read(name) for name in names}
    runtime_files = {name: data for name, data in files.items() if name.startswith('atmosphere/')}
    manifest = json.loads(files['provenance.json'])
    assert manifest['runtime_tested'] is False
    assert manifest['title_id'] == builder.TITLE_ID
    assert manifest['build_id'] == builder.BUILD_ID
    assert manifest['text_wrap_width_chars'] == builder.WRAP_WIDTH == 22.0
    assert manifest['dialogue_line_spacing_add_px'] == builder.DIALOGUE_LINE_SPACING_ADD == 3
    assert manifest['dictionary_highlight_count'] == 105
    assert manifest['dictionary_unlock_entry_count'] == 92
    checksums = {}
    for line in files['SHA256SUMS.txt'].decode('ascii').splitlines():
        digest, name = line.split('  ', 1)
        assert name not in checksums
        checksums[name] = digest
    assert set(checksums) == set(runtime_files) == set(manifest['payload_sha256'])
    for name, data in runtime_files.items():
        digest = sha(data)
        assert digest == checksums[name] == manifest['payload_sha256'][name]
        counts['packaged_payloads_sha256_checked'] += 1
    work.mkdir(parents=True, exist_ok=True)
    readback = work / ('readback_' + package.stem.split('_v')[-1].replace('.', ''))
    readback.mkdir(exist_ok=True)
    for name, data in runtime_files.items():
        target = readback / Path(name).name
        target.write_bytes(data)
    romfs_prefix = f'atmosphere/contents/{builder.TITLE_ID}/romfs/'
    source_index, source_scripts = builder.load_scripts(work)
    expected_entries, expected_scripts, targets, _, text_counts, translation_events = builder.prepare_translations(work, database)
    expected_highlights = [event for event in translation_events if event.get('kind') == 'dictionary_highlight']
    packaged_highlights = [event for event in manifest['events'] if event.get('kind') == 'dictionary_highlight']
    assert packaged_highlights == expected_highlights
    default_name_events = [event for event in manifest['events'] if event.get('kind') == 'default_name']
    assert len(default_name_events) == builder.EXPECTED_TRANSLATION_COUNTS['default_names'] == 6
    assert {event['script'] for event in default_name_events} == {'INIT', 'PRG_ROUTE', 'RELOAD'}
    new_script_entries, new_scripts = unpack_archive(runtime_files[romfs_prefix + 'SCRDATA.BIN'], runtime_files[romfs_prefix + 'SCRDATA.ARC'])
    assert [entry['name'] for entry in source_index] == [entry['name'] for entry in new_script_entries]
    assert [entry['name'] for entry in expected_entries] == [entry['name'] for entry in new_script_entries]
    encoding = {char: bytes.fromhex(info['code']) for char, info in manifest['font_aliases'].items()}
    modified_scripts = 0
    for entry in expected_entries:
        name = entry['name']
        original = expected_scripts[name][1]
        output = new_scripts[name]
        source_rows, source_error = disasm(original)
        output_rows, output_error = disasm(output)
        assert source_error is None and output_error is None and (len(source_rows) == len(output_rows))
        pending = dict(targets[name.upper()])
        changed = False
        for source_row, output_row in zip(source_rows, output_rows, strict=True):
            source_offset, source_opcode, source_size, source_id, _ = source_row
            output_offset, output_opcode, output_size, output_id, _ = output_row
            assert (source_opcode, source_id) == (output_opcode, output_id)
            before = builder.parse_operand_bytes(original, source_offset, source_size)
            after = builder.parse_operand_bytes(output, output_offset, output_size)
            assert len(before) == len(after)
            for operand_index, ((old_kind, old_value), (new_kind, new_value)) in enumerate(zip(before, after, strict=True)):
                target = pending.pop((source_offset, operand_index), None)
                assert old_kind == new_kind
                if target is None:
                    assert old_value == new_value, (name, source_id, operand_index)
                    counts['unchanged_operands_byte_identical'] += 1
                else:
                    expected_bytes = encode_target(target, encoding)
                    if source_opcode in (90, 252, 240):
                        source_text = old_value.decode('cp932')
                        output_text = new_value.decode('cp932')
                        source_highlights = builder.RE_GLOSSARY_EMPHASIS.findall(source_text)
                        target_highlights = builder.RE_GLOSSARY_EMPHASIS.findall(output_text)
                        if source_highlights:
                            assert len(source_highlights) == len(target_highlights), (name, source_id, source_text, output_text)
                            counts['dictionary_highlights_preserved'] += len(source_highlights)
                        else:
                            assert not target_highlights, (name, source_id, output_text)
                        assert output_text.count('%s') == source_text.count('%s'), (name, source_id, old_value, new_value)
                        counts['dynamic_macros_checked'] += source_text.count('%s')
                        visible_source, _ = builder.visible_source(source_text, {}, [])
                        for quote in ('「', '」'):
                            assert target.count(quote) >= visible_source.count(quote), (name, source_id, quote, visible_source, target)
                            counts['quote_markers_preserved'] += visible_source.count(quote)
                        for page in target.split('\\c'):
                            for line in page.split('\\n'):
                                assert display_width(line) <= builder.WRAP_WIDTH, (name, source_id, display_width(line), line)
                                counts['wrapped_dialogue_lines_within_22_chars'] += 1
                    assert new_value == expected_bytes, (name, source_id, operand_index, target)
                    changed = True
                    counts['translated_operands_read_back'] += 1
            counts['instructions_read_back'] += 1
        assert not pending, (name, pending)
        modified_scripts += changed
    assert modified_scripts == manifest['modified_script_count'] == 318
    assert counts['translated_operands_read_back'] == manifest['script_counts']['translated_operands'] == 45880
    assert counts['instructions_read_back'] == manifest['script_counts']['instructions_verified'] == 184458
    assert text_counts['dialogue_segment'] == 31806 and text_counts['title'] == 313 and (text_counts['option'] == 396)
    assert text_counts['dictionary_highlight'] == counts['dictionary_highlights_preserved'] == 105
    assert sum((event.get('kind') == 'dictionary_highlight' for event in manifest['events'])) == 105
    assert {event['dictionary_entry_id'] for event in expected_highlights} == set(range(92))
    font_entries, source_fonts = unpack_archive((work / 'romfs/FONTDATA.BIN').read_bytes(), (work / 'romfs/FONTDATA.ARC').read_bytes())
    new_font_entries, new_fonts = unpack_archive(runtime_files[romfs_prefix + 'FONTDATA.BIN'], runtime_files[romfs_prefix + 'FONTDATA.ARC'])
    assert [entry['name'] for entry in font_entries] == [entry['name'] for entry in new_font_entries]
    changed_font_members = {name for name in source_fonts if source_fonts[name] != new_fonts[name]}
    assert changed_font_members == {'FONTMARU', 'FONTKIRO', 'FONTMIN', 'UNICODE_SJIS'}
    aliases = {char: (bytes.fromhex(info['code']), info['glyph_index']) for char, info in manifest['font_aliases'].items()}
    assert manifest['font_render_size'] == builder.FONT_RENDER_SIZE == 38
    assert manifest['font_supersample'] == builder.FONT_SUPERSAMPLE == 8
    assert manifest['font_horizontal_shift_px'] == builder.FONT_HORIZONTAL_SHIFT == 0
    assert len(aliases) == manifest['font_character_aliases']
    alias_indices = [index for _, index in aliases.values()]
    assert len(alias_indices) == len(set(alias_indices))
    ranges, extended, glyph_index = builder.glyph_mapping((work / 'main.flat').read_bytes())
    for char, (code, index) in aliases.items():
        assert glyph_index(int.from_bytes(code, 'big')) == index
        counts['alias_character_codepoints_verified'] += 1
    reserved_indices = set()
    for _, _, instructions in expected_scripts.values():
        for _, _, _, _, operands in instructions:
            for kind, value in operands:
                if kind != 3:
                    continue
                for char in value:
                    try:
                        code = char.encode('cp932')
                    except UnicodeEncodeError:
                        continue
                    index = glyph_index(int.from_bytes(code, 'big'))
                    if index is not None:
                        reserved_indices.add(index)
    old_unicode_codes = defaultdict(list)
    for char, code in builder.read_unicode_table(source_fonts['UNICODE_SJIS']):
        old_unicode_codes[char].append(code)
    for text in builder.native_utf8_strings((work / 'main.flat').read_bytes()).values():
        for char in text:
            codes = old_unicode_codes.get(char, [])
            if not codes:
                try:
                    codes = [char.encode('cp932')]
                except UnicodeEncodeError:
                    codes = []
            for code in codes:
                index = glyph_index(int.from_bytes(code, 'big'))
                if index is not None:
                    reserved_indices.add(index)
    assert len(reserved_indices) == manifest['font_indices_reserved_for_original_text']
    assert set(alias_indices).isdisjoint(reserved_indices)
    assert len(alias_indices) <= builder.GLYPH_COUNT - len(reserved_indices)
    counts['original_glyph_indices_protected'] = len(reserved_indices)
    original_unicode_rows = builder.read_unicode_table(source_fonts['UNICODE_SJIS'])
    unicode_rows = builder.read_unicode_table(new_fonts['UNICODE_SJIS'])
    assert new_fonts['UNICODE_SJIS'].startswith(source_fonts['UNICODE_SJIS'])
    unicode_map = dict(unicode_rows)
    for char, code in manifest['native_private_use_aliases'].items():
        assert unicode_map[code] == aliases[char][0]
        counts['native_pua_font_mappings_verified'] += 1
    assert len(unicode_rows) == len(original_unicode_rows) + len(manifest['native_private_use_aliases'])
    for face in ('FONTMARU', 'FONTKIRO', 'FONTMIN'):
        original = Image.open(work / (face + '.bin')).convert('RGBA')
        delivered = Image.open(__import__('io').BytesIO(new_fonts[face])).convert('RGBA')
        assert original.size == delivered.size == (builder.CELL_COLUMNS * builder.WIDTH, builder.CELL_ROWS * builder.HEIGHT)
        changed_cells = set()
        for index in range(builder.GLYPH_COUNT):
            box = builder.cell_box(index)
            if original.crop(box).tobytes() != delivered.crop(box).tobytes():
                changed_cells.add(index)
        assert changed_cells == set(alias_indices), (face, len(changed_cells), len(alias_indices))
        for char, (_, index) in aliases.items():
            alpha = delivered.crop(builder.cell_box(index)).getchannel('A')
            assert alpha.getbbox() or char.isspace(), (face, char, index)
            counts['glyph_tiles_checked'] += 1
        counts['font_faces_read_back'] += 1
    native = (work / 'main.flat').read_bytes()
    ips_path = f'atmosphere/exefs_patches/Tsukikage_zhCN/{builder.BUILD_ID.upper()}.ips'
    ips_records = parse_ips(runtime_files[ips_path])
    native_targets = {**builder.PROMPTS, **builder.NATIVE_EXTRA_TEXT, **builder.NATIVE_BOOK_TEXT}
    assert len(ips_records) == len(native_targets) + len(builder.NATIVE_CODE_PATCHES)
    assert len(native_targets) == manifest['native_string_count']
    assert manifest['native_prompt_count'] == len(builder.PROMPTS) == 33
    assert builder.PROMPTS[792340] == '要中断事件回放并返回附加内容画面吗？'
    assert manifest['native_ui_text_count'] == len(builder.NATIVE_EXTRA_TEXT)
    assert len(builder.NATIVE_EXTRA_TEXT) == 16
    native_book_counts = Counter((builder.native_book_category(offset) for offset in builder.NATIVE_BOOK_TEXT))
    assert native_book_counts == Counter({'dictionary_term': 64, 'dictionary_entry': 92, 'character_profile': 27})
    assert manifest['native_dictionary_term_count'] == native_book_counts['dictionary_term']
    assert manifest['native_dictionary_entry_count'] == native_book_counts['dictionary_entry']
    assert manifest['native_character_profile_count'] == native_book_counts['character_profile']
    assert manifest['native_book_text_count'] == len(builder.NATIVE_BOOK_TEXT) == 183
    assert len(manifest['native_book_text']) == 183
    assert builder.NATIVE_EXTRA_TEXT[779462] == '收藏夹中还没有登记内容'
    assert builder.NATIVE_EXTRA_TEXT[797555] == '没有对话内容也没关系？'
    assert builder.NATIVE_EXTRA_TEXT[811049] == '附加内容回放时无法使用'
    warning_lines = builder.NATIVE_EXTRA_TEXT[839835].split('\n')
    assert warning_lines == ['\x01\x02\x03\x06\x07\x08' + '\u3000' * 3 + ' 已开启自动存档功能', '存档图标显示在画面左上角期间', '\u3000' * 5 + ' 请勿关闭电源']
    assert builder.PROMPTS[820806].endswith('系统存档数据保存失败\n\u3000\u3000\u3000要取消系统存档吗？0')
    assert builder.PROMPTS[839775].startswith('\U000f0005\U000f0088\U000f0002')
    pua_reverse = {pua: char for char, pua in manifest['native_private_use_aliases'].items()}
    for offset, target in native_targets.items():
        original_end = native.index(0, offset)
        original = builder.decode_native_bytes(native[offset:original_end])
        delivered = ips_records.pop(offset)
        pua_text = ''.join((manifest['native_private_use_aliases'].get(char, char) for char in target))
        encoded_target = builder.encode_native_bytes(pua_text, {})
        expected = encoded_target + b'\x00' * (original_end - offset + 1 - len(encoded_target))
        assert delivered == expected, hex(offset)
        string_record = next((row for row in manifest['native_strings'] if row['offset'] == hex(offset)))
        if offset in builder.PROMPTS:
            category = 'prompt'
        elif offset in builder.NATIVE_EXTRA_TEXT:
            category = 'ui_text'
        else:
            category = builder.native_book_category(offset)
        assert string_record['category'] == category
        assert string_record['source'] == original and string_record['translation'] == target
        expected_references = [hex(reference) for reference in builder.native_references(native, offset)]
        assert string_record['references'] == expected_references
        if category == 'prompt':
            counts['native_prompts_with_direct_reference'] += bool(expected_references)
        else:
            counts['native_ui_text_with_direct_reference'] += bool(expected_references)
        resolved = ''.join((pua_reverse.get(char, char) for char in pua_text))
        assert resolved == target
        assert (re.findall('%(?:%|\\d*\\$?[dsf])', original), builder.native_control_signature(original), builder.native_line_indents(original), original.count('\n')) == (re.findall('%(?:%|\\d*\\$?[dsf])', target), builder.native_control_signature(target), builder.native_line_indents(target), target.count('\n'))
        assert re.findall('\\{\\{[A-Z]+_[a-z0-9]+\\}\\}', original) == re.findall('\\{\\{[A-Z]+_[a-z0-9]+\\}\\}', target)
        if category in {'dictionary_term', 'dictionary_entry', 'character_profile'}:
            assert resolved == builder.NATIVE_BOOK_TEXT[offset]
            counts['native_book_text_read_back'] += 1
        counts['native_string_literal_bytes_checked'] += 1
    code_patch_manifest = {row['offset']: row for row in manifest['native_code_patches']}
    assert set(code_patch_manifest) == {hex(offset) for offset in builder.NATIVE_CODE_PATCHES}
    for offset, replacement in builder.NATIVE_CODE_PATCHES.items():
        delivered = ips_records.pop(offset)
        row = code_patch_manifest[hex(offset)]
        original = native[offset:offset + len(replacement)]
        assert delivered == replacement
        assert original == builder.NATIVE_CODE_PATCH_ORIGINALS[offset]
        assert original.hex() == row['original_bytes']
        assert replacement.hex() == row['patched_bytes']
        counts['native_code_patches_checked'] += 1
    assert not ips_records
    assert counts['native_prompts_with_direct_reference'] == sum((bool(row['references']) for row in manifest['native_prompts']))
    assert counts['native_ui_text_with_direct_reference'] == sum((bool(row['references']) for row in manifest['native_ui_text']))
    assert sha(runtime_files[ips_path]) == manifest['payload_sha256'][ips_path]
    receipt = {'archive': str(package), 'archive_bytes': package.stat().st_size, 'archive_sha256': sha(package.read_bytes()), 'runtime_tested': False, 'script_dialogue_segments': text_counts['dialogue_segment'], 'script_chapter_titles': text_counts['title'], 'script_choices': text_counts['option'], 'native_system_prompts': len(builder.PROMPTS), 'native_ui_text': len(builder.NATIVE_EXTRA_TEXT), 'native_dictionary_terms': native_book_counts['dictionary_term'], 'native_dictionary_entries': native_book_counts['dictionary_entry'], 'native_character_profile_text': native_book_counts['character_profile'], 'dialogue_line_spacing_add_px': manifest['dialogue_line_spacing_add_px'], 'native_code_patches': manifest['native_code_patches'], 'font_aliases': len(aliases), 'font_alias_capacity': manifest['font_alias_capacity'], 'quote_edge_restorations': sum((event.get('kind') == 'quote_edge_restored' for event in manifest['events'])), 'checks': dict(counts)}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, ensure_ascii=False, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_a96cc72b18'))
    parser.add_argument('--database', type=Path, default=Path(_ptp_config.value('input_c2bd1e21d3')))
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    verify(args.work, args.database, args.package, args.report)
if __name__ == '__main__':
    main()
