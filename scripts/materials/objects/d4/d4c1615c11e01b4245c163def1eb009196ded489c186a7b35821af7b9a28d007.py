from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import bisect
import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
from collections import Counter, defaultdict, deque
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from haruka6_cdar import CDAR
BUILDER_PATH = ROOT / 'tools' / 'build_haruka6_patch.py'
EXTRACTOR_PATH = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts' / 'haruka6_extract.py'
if not EXTRACTOR_PATH.is_file():
    EXTRACTOR_PATH = ROOT / 'tools' / '__pycache__' / 'haruka6_extract.cpython-313.pyc'

def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
BUILDER = load_module('haruka6_patch_builder_for_verify', BUILDER_PATH)
EXTRACTOR = load_module('haruka6_extract_for_verify', EXTRACTOR_PATH)
DIALOGUE_GLYPH_COLUMNS = 34
DIALOGUE_GLYPHS_PER_PAGE = 136
DIALOGUE_GLYPH_SIZE = 60

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()

def verify_archive(source_path: Path, candidate_path: Path, expected_sha256: str, expected_changed: int) -> dict:
    if sha256(candidate_path) != expected_sha256:
        raise AssertionError((candidate_path.name, 'archive hash mismatch'))
    source = CDAR(source_path)
    candidate = CDAR(candidate_path)
    changed = []
    try:
        if source.count != candidate.count:
            raise AssertionError((candidate_path.name, source.count, candidate.count))
        for index in range(source.count):
            original_payload = source.raw(index)
            candidate_payload = candidate.raw(index)
            if original_payload == candidate_payload:
                continue
            changed.append(index)
            candidate.data(index)
        if len(changed) != expected_changed:
            raise AssertionError((candidate_path.name, 'changed entry count', len(changed), expected_changed))
        return {'entries': source.count, 'changed_entries': len(changed), 'changed_indices': changed, 'sha256': expected_sha256, 'changed_payloads_decompress': True, 'unchanged_payloads_byte_identical': True}
    finally:
        source.close()
        candidate.close()

def verify_embedded_script_archives(source_dir: Path, output_dir: Path, work: Path) -> dict:
    results = {}
    source_common = CDAR(source_dir / 'DATA_CMN.BIN')
    candidate_common = CDAR(output_dir / 'DATA_CMN.BIN')
    try:
        with tempfile.TemporaryDirectory(prefix='haruka6_nested_verify_', dir=work) as temp_name:
            temp_dir = Path(temp_name)
            for nested_index, game, filename in ((1363, 'ORG', 'DATA_ORG.BIN'), (1491, 'PK', 'DATA_PK.BIN')):
                source_path = temp_dir / f'source_{nested_index}.cdar'
                candidate_path = temp_dir / f'candidate_{nested_index}.cdar'
                source_path.write_bytes(source_common.data(nested_index))
                candidate_path.write_bytes(candidate_common.data(nested_index))
                source_nested = CDAR(source_path)
                candidate_nested = CDAR(candidate_path)
                source_root = CDAR(source_dir / filename)
                candidate_root = CDAR(output_dir / filename)
                try:
                    if source_nested.count != candidate_nested.count:
                        raise AssertionError(('nested archive entry count', nested_index))
                    root_by_hash: dict[int, list[int]] = defaultdict(list)
                    for index, value in enumerate(source_root.hashes):
                        root_by_hash[value].append(index)
                    mapped = 0
                    unmatched = 0
                    changed = 0
                    for index, value in enumerate(source_nested.hashes):
                        matches = root_by_hash.get(value, [])
                        source_data = source_nested.data(index)
                        candidate_data = candidate_nested.data(index)
                        if not matches:
                            unmatched += 1
                            if candidate_data != source_data:
                                raise AssertionError(('unmatched nested entry changed', nested_index, index))
                            continue
                        if len(matches) != 1:
                            raise AssertionError(('ambiguous nested resource hash', nested_index, value))
                        root_index = matches[0]
                        if source_data != source_root.data(root_index):
                            raise AssertionError(('source nested copy mismatch', nested_index, index, root_index))
                        if candidate_data != candidate_root.data(root_index):
                            raise AssertionError(('translated nested copy mismatch', nested_index, index, root_index))
                        mapped += 1
                        changed += candidate_data != source_data
                    if changed != len(verify_archive_changed_indices(source_root, candidate_root)):
                        raise AssertionError(('nested translated entry count', nested_index, changed))
                    results[str(nested_index)] = {'game': game, 'mapped_entries': mapped, 'unmatched_entries_preserved': unmatched, 'changed_entries': changed, 'nested_matches_root_candidate': True}
                finally:
                    source_nested.close()
                    candidate_nested.close()
                    source_root.close()
                    candidate_root.close()
    finally:
        source_common.close()
        candidate_common.close()
    return results

def verify_archive_changed_indices(source: CDAR, candidate: CDAR) -> list[int]:
    if source.count != candidate.count:
        raise AssertionError(('archive entry count changed', source.path, candidate.path))
    changed = []
    for index in range(source.count):
        if source.data(index) != candidate.data(index):
            changed.append(index)
    return changed

def texture_pages(data: bytes) -> list[tuple[int, int, int, int]]:
    header_size, texture_count = struct.unpack_from('<II', data, 12)
    offsets = struct.unpack_from('<' + str(texture_count) + 'I', data, header_size)
    textures = []
    for index, offset in enumerate(offsets):
        position = header_size + offset
        dimensions = data[position + 2]
        width = 1 << (dimensions & 15)
        height = 1 << (dimensions >> 4)
        next_position = header_size + offsets[index + 1] if index + 1 < texture_count else len(data)
        payload_start = position + 8
        textures.append((payload_start, next_position - payload_start, width, height))
    return textures

def alpha_palette(alpha0: int, alpha1: int) -> tuple[int, ...]:
    if alpha0 > alpha1:
        return (alpha0, alpha1) + tuple((((7 - index) * alpha0 + index * alpha1) // 7 for index in range(1, 7)))
    return (alpha0, alpha1, (4 * alpha0 + alpha1) // 5, (3 * alpha0 + 2 * alpha1) // 5, (2 * alpha0 + 3 * alpha1) // 5, (alpha0 + 4 * alpha1) // 5, 0, 255)

def dialogue_font_cell(rank: int) -> tuple[int, int, int]:
    page, slot = divmod(rank, DIALOGUE_GLYPHS_PER_PAGE)
    row, column = divmod(slot, DIALOGUE_GLYPH_COLUMNS)
    return (page, column * DIALOGUE_GLYPH_SIZE, row * DIALOGUE_GLYPH_SIZE)

def unique_member_index(archive: CDAR, resource_hash: int) -> int:
    matches = [index for index, value in enumerate(archive.hashes) if value == resource_hash]
    if len(matches) != 1:
        raise AssertionError(('expected one CDAR resource', hex(resource_hash), matches))
    return matches[0]

def verify_glyph(payload: bytes, width: int, x: int, y: int) -> tuple[bool, tuple[int, int, int, int] | None]:
    block_columns = width // 4
    has_transparent = False
    visible_x = []
    visible_y = []
    for target_y in range(y, y + DIALOGUE_GLYPH_SIZE):
        for target_x in range(x, x + DIALOGUE_GLYPH_SIZE):
            block_index = target_y // 4 * block_columns + target_x // 4
            start = block_index * 16
            alpha0, alpha1 = (payload[start], payload[start + 1])
            palette = alpha_palette(alpha0, alpha1)
            pixel = target_y % 4 * 4 + target_x % 4
            selectors = int.from_bytes(payload[start + 2:start + 8], 'little')
            alpha = palette[selectors >> pixel * 3 & 7]
            has_transparent |= alpha == 0
            if alpha >= 16:
                visible_x.append(target_x - x)
                visible_y.append(target_y - y)
    if not visible_x:
        return (has_transparent, None)
    return (has_transparent, (min(visible_x), min(visible_y), max(visible_x) + 1, max(visible_y) + 1))

def verify_font(source_path: Path, candidate_path: Path, output_dir: Path, work: Path, report: dict) -> dict:
    source = CDAR(source_path)
    candidate = CDAR(candidate_path)
    try:
        mapping = json.loads((output_dir / 'carrier_map.json').read_text(encoding='utf-8'))
        main = (work / 'main.flat').read_bytes()
        table_pointer = struct.unpack_from('<Q', main, 7480424)[0]
        static_codes = struct.unpack_from('<7294H', main, table_pointer)
        carrier_codes = {character: int(code, 16) for character, code in mapping.items()}
        if len(set(carrier_codes)) != len(carrier_codes):
            raise AssertionError('font carrier codes are not unique')
        glyph_indices = {}
        for character, code in carrier_codes.items():
            if BUILDER.carrier_unicode(code) is None:
                raise AssertionError(('carrier code is not valid CP932', character, hex(code)))
            index = bisect.bisect_left(static_codes, code)
            if index >= len(static_codes) or static_codes[index] != code:
                raise AssertionError(('carrier absent from native CP932 font table', character, hex(code)))
            glyph_indices[character] = index
        if len(set(glyph_indices.values())) != len(glyph_indices):
            raise AssertionError('font carrier indices are not unique')
        if len(mapping) != report['font']['carrier_character_count']:
            raise AssertionError('carrier map count does not match build report')
        font_banks = [(f'root_{entry_index}', 'fill' if entry_index == 128 else 'outline', source.data(entry_index), candidate.data(entry_index)) for entry_index in (128, 563)]
        parent_hash = 1087998484
        parent_index = unique_member_index(source, parent_hash)
        if unique_member_index(candidate, parent_hash) != parent_index:
            raise AssertionError('nested font pack moved in outer CDAR')
        source_nested_data = source.data(parent_index)
        candidate_nested_data = candidate.data(parent_index)
        if source_nested_data == candidate_nested_data:
            raise AssertionError('runtime font pack was not changed')
        nested_bank_indices = {}
        with tempfile.TemporaryDirectory(prefix='haruka6_font_verify_', dir=work) as temp_name:
            temp_dir = Path(temp_name)
            source_nested_path = temp_dir / 'source.cdar'
            candidate_nested_path = temp_dir / 'candidate.cdar'
            source_nested_path.write_bytes(source_nested_data)
            candidate_nested_path.write_bytes(candidate_nested_data)
            source_nested = CDAR(source_nested_path)
            candidate_nested = CDAR(candidate_nested_path)
            try:
                if source_nested.count != candidate_nested.count or source_nested.hashes != candidate_nested.hashes:
                    raise AssertionError('nested font pack table changed')
                expected_nested_members = set()
                for resource_hash, role in ((370495806, 'fill'), (1569746661, 'outline')):
                    source_index = unique_member_index(source_nested, resource_hash)
                    candidate_index = unique_member_index(candidate_nested, resource_hash)
                    if source_index != candidate_index:
                        raise AssertionError(('nested font bank moved', role, source_index, candidate_index))
                    if source_nested.raw(source_index) == candidate_nested.raw(candidate_index):
                        raise AssertionError(('runtime nested font bank is unchanged', role, source_index))
                    expected_nested_members.add(source_index)
                    nested_bank_indices[role] = source_index
                    font_banks.append((f'nested_{parent_index}_{source_index}', role, source_nested.data(source_index), candidate_nested.data(candidate_index)))
                for index in range(source_nested.count):
                    if index not in expected_nested_members and source_nested.raw(index) != candidate_nested.raw(index):
                        raise AssertionError(('unexpected nested font pack member change', index))
            finally:
                source_nested.close()
                candidate_nested.close()
        banks = {}
        for bank_id, role, original, patched in font_banks:
            expected = report['common_archive']['changed_entries']
            if len(original) != len(patched) or not expected:
                raise AssertionError(('font bank size or archive entry mismatch', bank_id))
            old_textures = texture_pages(original)
            textures = texture_pages(patched)
            if len(old_textures) != len(textures) or len(textures) < BUILDER.FONT_PAGE_COUNT:
                raise AssertionError(('font texture count', bank_id))
            for index in range(BUILDER.FONT_PAGE_COUNT):
                if (textures[index][1], textures[index][2:]) != (524288, (2048, 256)):
                    raise AssertionError(('font page layout', bank_id, index, textures[index]))
            for index in range(BUILDER.FONT_PAGE_COUNT, len(textures)):
                old_start, old_size, _old_width, _old_height = old_textures[index]
                start, size, _width, _height = textures[index]
                if original[old_start:old_start + old_size] != patched[start:start + size]:
                    raise AssertionError(('non-font texture changed', entry_index, index))
            checked = 0
            glyph_sizes = []
            original_han_sizes = []
            allowed_blocks = set()
            for glyph_index in glyph_indices.values():
                page, x, y = dialogue_font_cell(glyph_index)
                for block_y in range(y // 4, (y + DIALOGUE_GLYPH_SIZE - 1) // 4 + 1):
                    for block_x in range(x // 4, (x + DIALOGUE_GLYPH_SIZE - 1) // 4 + 1):
                        allowed_blocks.add((page, block_y * (2048 // 4) + block_x))
            for table_index, code in enumerate(static_codes):
                character_codepoint = BUILDER.carrier_unicode(code)
                if character_codepoint is None or character_codepoint < 13312:
                    continue
                page, x, y = dialogue_font_cell(table_index)
                start, _size, width, _height = old_textures[page]
                _transparent, bbox = verify_glyph(original[start:start + old_textures[page][1]], width, x, y)
                if bbox is not None:
                    original_han_sizes.append((bbox[2] - bbox[0], bbox[3] - bbox[1]))
            for character, glyph_index in glyph_indices.items():
                expected_cell = dialogue_font_cell(glyph_index)
                if BUILDER.native_font_cell(glyph_index) != expected_cell:
                    raise AssertionError(('builder font slot differs from independent native slot', glyph_index))
                page, x, y = expected_cell
                if page >= BUILDER.FONT_PAGE_COUNT:
                    raise AssertionError(('carrier beyond atlas', character, glyph_index))
                start, _size, width, _height = textures[page]
                has_transparent, bbox = verify_glyph(patched[start:start + textures[page][1]], width, x, y)
                if not has_transparent or bbox is None:
                    raise AssertionError(('glyph alpha validation failed', character, bank_id))
                glyph_sizes.append((bbox[2] - bbox[0], bbox[3] - bbox[1]))
                checked += 1
            source_payloads = [original[start:start + size] for start, size, _width, _height in old_textures[:BUILDER.FONT_PAGE_COUNT]]
            candidate_payloads = [patched[start:start + size] for start, size, _width, _height in textures[:BUILDER.FONT_PAGE_COUNT]]
            for page, (source_payload, candidate_payload) in enumerate(zip(source_payloads, candidate_payloads)):
                if len(source_payload) != len(candidate_payload):
                    raise AssertionError(('font page payload size changed', entry_index, page))
                for block_index in range(len(source_payload) // 16):
                    old_block = source_payload[block_index * 16:block_index * 16 + 16]
                    new_block = candidate_payload[block_index * 16:block_index * 16 + 16]
                    if (page, block_index) not in allowed_blocks and old_block != new_block:
                        raise AssertionError(('font pixels changed outside allocated glyph slots', bank_id, page, block_index))
                    if old_block[8:] != new_block[8:]:
                        raise AssertionError(('font color block changed', bank_id, page, block_index))
            median = lambda values: sorted(values)[len(values) // 2]
            median_bbox = [median([item[0] for item in glyph_sizes]), median([item[1] for item in glyph_sizes])]
            if not original_han_sizes:
                raise AssertionError(('no original Han glyphs available for size reference', bank_id))
            reference_bbox = [median([item[0] for item in original_han_sizes]), median([item[1] for item in original_han_sizes])]
            if any((abs(actual - expected) > 2 for actual, expected in zip(median_bbox, reference_bbox))):
                raise AssertionError(('rendered glyph size differs from original native glyph cell', role, median_bbox, reference_bbox))
            banks[bank_id] = {'role': role, 'checked_glyphs': checked, 'median_alpha_bbox_px': median_bbox, 'source_han_median_alpha_bbox_px': reference_bbox}
        return {'carrier_characters': len(mapping), 'native_lookup_entries': len(static_codes), 'carrier_glyph_indices': len(glyph_indices), 'native_cell_layout': 'CP932 lookup rank; one 60x60 glyph per slot; 34x4=136 slots/page', 'banks': banks, 'runtime_font_pack': {'outer_member': parent_index, 'outer_resource_hash': f'{parent_hash:08X}', 'nested_banks': nested_bank_indices, 'unchanged_nested_members': source_nested.count - len(nested_bank_indices)}}
    finally:
        source.close()
        candidate.close()

def decode_display(data: bytes, carrier_map: dict[int, str]) -> str:
    output = []
    index = 0
    while index < len(data):
        first = data[index]
        if first < 128:
            output.append(chr(first))
            index += 1
            continue
        if (129 <= first <= 159 or 224 <= first <= 252) and index + 1 < len(data):
            code = first << 8 | data[index + 1]
            character = carrier_map.get(code)
            if character is None:
                character = data[index:index + 2].decode('cp932', errors='replace')
            output.append(character)
            index += 2
            continue
        output.append(data[index:index + 1].decode('cp932', errors='replace'))
        index += 1
    return ''.join(output)

def verify_encoded_message(message: dict, translated: str, output_message: dict, carrier_codes: dict[str, int], resolver, term_labels: dict[str, str], max_width: float | None, preserve_slot_capacity: bool=True) -> int:
    parts, segments = BUILDER.split_target_by_macros(message, translated)
    if parts is None:
        raise AssertionError(('ledger translation no longer aligns with native variables', message['source']))
    expected_payloads = []
    anchor_total = 0

    def encode(text: str) -> bytes:
        output = bytearray()
        for character in text:
            if ord(character) < 128:
                output.append(ord(character))
            elif BUILDER.is_native_symbol(character) or character not in carrier_codes:
                output.extend(character.encode('cp932'))
            else:
                code = carrier_codes[character]
                output.extend((code >> 8, code & 255))
        return bytes(output)
    for part, slots in zip(parts, segments):
        if max_width is not None:
            wrapped = BUILDER.wrap_display_text(part, max_width)
            if any((BUILDER.display_text_width(line) > max_width for line in wrapped.split('\n'))):
                raise AssertionError(('wrapped line exceeds measured width', max_width, message['source']))
        if not slots:
            if part:
                expected_payloads.append(encode(part))
            continue
        allocated, _anchor_count = BUILDER.allocate_translation_part(part, slots, encode, resolver, term_labels, max_width, preserve_slot_capacity)
        anchor_total += _anchor_count
        for slot, payload in allocated:
            expected_payloads.append(payload)
    actual_payloads = [token['body'] for token in output_message['tokens'] if token['kind'] == 'text']
    if actual_payloads != expected_payloads:
        raise AssertionError(('stored text bytes differ from translation', message['source']))
    return anchor_total

def non_text_stream(data: bytes) -> tuple[bytes, tuple[int, ...]]:
    output = bytearray()
    cursor = 0
    text_record_lengths = []
    for offset, _op, _value, text in EXTRACTOR.walk_safe(data):
        if text is None:
            continue
        if offset < cursor or offset + 3 > len(data) or data[offset] != 4:
            raise AssertionError(('invalid or overlapping text record', offset))
        length = struct.unpack_from('<H', data, offset + 1)[0]
        end = offset + 3 + length
        if length < 1 or end > len(data) or data[end - 1] != 0:
            raise AssertionError(('invalid text record extent', offset, length))
        output.extend(data[cursor:offset])
        cursor = end
        text_record_lengths.append(length)
    output.extend(data[cursor:])
    return (bytes(output), tuple(text_record_lengths))

def verify_story(source_dir: Path, output_dir: Path, work: Path, report: dict, archive_results: dict, allow_script_expansion: bool=False) -> dict:
    if allow_script_expansion:
        raise AssertionError('expanded script text records cannot be verified safe until byte-offset references are proven')
    mapping = json.loads((output_dir / 'carrier_map.json').read_text(encoding='utf-8'))
    carrier_codes = {character: int(code, 16) for character, code in mapping.items()}
    ledger = defaultdict(deque)
    resolver = BUILDER.TranslationResolver(*BUILDER.load_translations(work / 'translations.sqlite'))
    dictionary_terms, _labels, _stats = BUILDER.load_dictionary_terms(resolver, work)
    with (output_dir / 'translation_ledger.jsonl').open('r', encoding='utf-8') as stream:
        for line in stream:
            item = json.loads(line)
            if 'source' in item:
                ledger[item['game'], item['entry'], item['source']].append(item['translation'])
    checked = 0
    semantic_style_anchors = 0
    control_flow_entries = 0
    verified_source_text_records = 0
    verified_candidate_text_records = 0
    dialogue_width_limited_messages = 0
    dictionary_width_limited_messages = 0
    surface_width_limited_messages = Counter()
    native_button_symbols_checked = 0
    expanded_script_entries = 0
    script_length_delta_bytes = 0
    expanded_text_records = 0
    for game, filename in (('ORG', 'DATA_ORG.BIN'), ('PK', 'DATA_PK.BIN')):
        original = CDAR(source_dir / filename)
        candidate = CDAR(output_dir / filename)
        try:
            entry_indices = sorted({entry_index for ledger_game, entry_index, _source in ledger if ledger_game == game})
            entry_index_set = set(entry_indices)
            dictionary_entries = BUILDER.glossary_description_entry_indices(original, game)
            for entry_index in entry_indices:
                try:
                    old_data = original.data(entry_index)
                    new_data = candidate.data(entry_index)
                except Exception:
                    continue
                if entry_index in entry_index_set:
                    if len(old_data) != len(new_data) and (not allow_script_expansion):
                        raise AssertionError((filename, entry_index, 'script byte length changed', len(old_data), len(new_data)))
                    if len(old_data) != len(new_data):
                        expanded_script_entries += 1
                        script_length_delta_bytes += len(new_data) - len(old_data)
                    old_non_text, old_text_count = non_text_stream(old_data)
                    new_non_text, new_text_count = non_text_stream(new_data)
                    if old_non_text != new_non_text or len(old_text_count) != len(new_text_count):
                        raise AssertionError((filename, entry_index, 'script control/data stream changed', old_text_count, new_text_count))
                    if not allow_script_expansion and old_text_count != new_text_count:
                        raise AssertionError((filename, entry_index, 'script control/data stream changed', old_text_count, new_text_count))
                    control_flow_entries += 1
                    verified_source_text_records += len(old_text_count)
                    verified_candidate_text_records += len(new_text_count)
                    expanded_text_records += sum((new > old for old, new in zip(old_text_count, new_text_count)))
                old_messages = BUILDER.message_groups(old_data)
                new_messages = BUILDER.message_groups(new_data)
                instructions = EXTRACTOR.walk_safe(old_data)
                instruction_indices = {instruction[0]: index for index, instruction in enumerate(instructions)}
                if len(old_messages) != len(new_messages):
                    raise AssertionError((filename, entry_index, 'message count changed', len(old_messages), len(new_messages)))
                for old_message, new_message in zip(old_messages, new_messages):
                    old_variables = [token['value'] for token in old_message['tokens'] if token['kind'] == 'variable']
                    new_variables = [token['value'] for token in new_message['tokens'] if token['kind'] == 'variable']
                    if old_variables != new_variables:
                        raise AssertionError((filename, entry_index, 'native variables changed'))
                    source_text = EXTRACTOR.clean_message(old_message['source'])
                    translations = ledger[game, entry_index, source_text]
                    if translations:
                        expected = translations.popleft()
                        source_symbols = BUILDER.native_button_symbols(source_text)
                        translated_symbols = BUILDER.native_button_symbols(expected)
                        if source_symbols != translated_symbols:
                            raise AssertionError((filename, entry_index, 'native button symbol sequence changed', source_text, expected, source_symbols, translated_symbols))
                        native_button_symbols_checked += len(source_symbols)
                        source_message = dict(old_message)
                        source_message['source'] = source_text
                        game_key = 'main' if game == 'ORG' else 'fd'
                        max_width = BUILDER.message_max_width(source_message, instructions, instruction_indices, entry_index, dictionary_entries, BUILDER.SOURCE_LAYOUT_WIDTHS)
                        surface = BUILDER.message_surface_key(source_message, instructions, instruction_indices, entry_index, dictionary_entries)
                        dialogue_width_limited_messages += int(surface == 'dialogue')
                        dictionary_width_limited_messages += int(max_width == BUILDER.DICTIONARY_MAX_WIDTH)
                        surface_width_limited_messages[surface] += 1
                        semantic_style_anchors += verify_encoded_message(source_message, expected, new_message, carrier_codes, resolver, dictionary_terms[game_key], max_width, not allow_script_expansion)
                        checked += 1
            remaining = sum((len(rows) for key, rows in ledger.items() if key[0] == game))
            if remaining:
                raise AssertionError((filename, 'ledger rows not matched', remaining))
            permitted_changes = set(entry_indices) | {914 if game == 'ORG' else 1302}
            changed_indices = archive_results[filename]['changed_indices']
            unexpected_changes = sorted(set(changed_indices) - permitted_changes)
            if unexpected_changes:
                raise AssertionError((filename, 'unexpected non-story resources changed', unexpected_changes[:20]))
        finally:
            original.close()
            candidate.close()
    if checked != sum((report['files'][filename]['story']['translated'] for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN'))):
        raise AssertionError(('story ledger check count', checked))
    expected_anchors = sum((report['files'][filename]['story'].get('semantic_style_anchors', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    if semantic_style_anchors != expected_anchors:
        raise AssertionError(('semantic style anchor count', semantic_style_anchors, expected_anchors))
    expected_surface_counts = report.get('text_layout', {}).get('surface_message_counts')
    if expected_surface_counts != dict(surface_width_limited_messages):
        raise AssertionError(('screen-surface message counts differ', expected_surface_counts, dict(surface_width_limited_messages)))
    return {'ledger_rows': checked, 'native_variables_preserved': True, 'semantic_style_anchors': semantic_style_anchors, 'control_flow_and_numeric_data_preserved': not allow_script_expansion, 'non_text_control_and_numeric_bytes_unchanged': True, 'control_flow_entries_checked': control_flow_entries, 'source_text_records_checked': verified_source_text_records, 'candidate_text_records_checked': verified_candidate_text_records, 'dialogue_width_limited_messages': dialogue_width_limited_messages, 'dictionary_width_limited_messages': dictionary_width_limited_messages, 'surface_width_limited_messages': dict(surface_width_limited_messages), 'native_button_symbols_checked': native_button_symbols_checked, 'expanded_script_entries': expanded_script_entries, 'script_length_delta_bytes': script_length_delta_bytes, 'expanded_text_records': expanded_text_records, 'expanded_text_record_bytes': script_length_delta_bytes, 'script_entry_lengths_unchanged': expanded_script_entries == 0, 'non_text_instruction_stream_unchanged': True, 'surface_max_width_cells': BUILDER.SOURCE_LAYOUT_WIDTHS, 'dictionary_description_max_width_cells': BUILDER.DICTIONARY_MAX_WIDTH, 'text_width_limits_verified': True, 'per_entry_script_lengths_unchanged': expanded_script_entries == 0, 'only_translated_scripts_and_term_tables_changed': True}

def verify_dictionary(source_dir: Path, output_dir: Path, work: Path, mapping: dict[int, str]) -> dict:
    resolver = BUILDER.TranslationResolver(*BUILDER.load_translations(work / 'translations.sqlite'))
    dictionary_terms, _labels, _stats = BUILDER.load_dictionary_terms(resolver, work)
    verified = {}
    for game, filename, term_index, game_key in (('ORG', 'DATA_ORG.BIN', 914, 'main'), ('PK', 'DATA_PK.BIN', 1302, 'fd')):
        original = CDAR(source_dir / filename)
        candidate = CDAR(output_dir / filename)
        try:
            old_table = original.data(term_index)
            new_table = candidate.data(term_index)
            anchor = old_table.rfind('ダリウス'.encode('cp932'))
            if anchor < 4:
                raise AssertionError((filename, 'glossary anchor missing'))
            base = anchor - 4
            matched = 0
            ruby_readings_cleared = 0
            for record_id in range(1200):
                record_offset = base - 64 + record_id * 64
                if record_offset + 64 > len(old_table):
                    break
                field = old_table[record_offset + 4:record_offset + 24].split(b'\x00', 1)[0]
                if not field:
                    continue
                try:
                    source_label = field.decode('cp932')
                except UnicodeError:
                    continue
                target = dictionary_terms[game_key].get(source_label)
                if target is None:
                    continue
                translated_field = new_table[record_offset + 4:record_offset + 24].split(b'\x00', 1)[0]
                actual = decode_display(translated_field, mapping)
                if actual != target:
                    raise AssertionError((filename, 'glossary label mismatch', source_label, target, actual))
                original_reading = old_table[record_offset + 24:record_offset + 44]
                translated_reading = new_table[record_offset + 24:record_offset + 44]
                if any(translated_reading):
                    raise AssertionError((filename, 'glossary ruby reading remains', source_label))
                ruby_readings_cleared += int(any(original_reading))
                matched += 1
            if matched != 397:
                raise AssertionError((filename, 'glossary labels', matched))
            verified[filename] = {'translated_labels': matched, 'ruby_readings_cleared': ruby_readings_cleared}
        finally:
            original.close()
            candidate.close()
    return verified

def verify_name_tables(source_dir: Path, output_dir: Path, work: Path, mapping: dict[int, str], allow_untranslated: bool=False) -> dict:
    resolver = BUILDER.TranslationResolver(*BUILDER.load_translations(work / 'translations.sqlite'))
    carrier_codes = {character: code for code, character in mapping.items()}

    def encode_display(text: str) -> bytes:
        output = bytearray()
        for character in text:
            if ord(character) < 128:
                output.append(ord(character))
            elif BUILDER.is_native_symbol(character) or character not in carrier_codes:
                output.extend(character.encode('cp932'))
            else:
                code = carrier_codes[character]
                output.extend((code >> 8, code & 255))
        return bytes(output)
    results = {}
    for game, filename, term_index, game_key, ranges in (('ORG', 'DATA_ORG.BIN', 914, 'main', ((0, 1024), (2048, 102336), (127616, 185092))), ('PK', 'DATA_PK.BIN', 1302, 'fd', ((0, 1024), (2048, 126976), (159744, 226432)))):
        original = CDAR(source_dir / filename)
        candidate = CDAR(output_dir / filename)
        try:
            old_table = original.data(term_index)
            new_table = candidate.data(term_index)
            counts = Counter()
            glossary_label_ranges = BUILDER.dictionary_term_label_ranges(old_table)
            for start, end in ranges:
                for offset, source, raw in BUILDER.table_strings(old_table, start, end):
                    if any((field_start < offset + len(raw) and offset < field_end for field_start, field_end in glossary_label_ranges)):
                        counts['glossary_label_fields_preserved'] += 1
                        continue
                    prefix = BUILDER.table_string_prefix(raw, source)
                    if prefix is None:
                        counts['skipped_prefix_or_format'] += 1
                        continue
                    field_size = len(raw) + 1
                    if BUILDER.is_kana_reading(source):
                        expected = prefix + b'\x00' * (field_size - len(prefix))
                        counts['ruby_readings_cleared'] += 1
                    elif source in BUILDER.NON_DISPLAY_TABLE_STRINGS:
                        expected = old_table[offset:offset + field_size]
                        counts['non_display_format_preserved'] += 1
                    else:
                        target, _method = BUILDER.resolve_fixed_table_translation(source, resolver)
                        if target is None:
                            if not allow_untranslated:
                                raise AssertionError((filename, 'untranslated fixed visible string', source))
                            encoded_source = encode_display(source)
                            expected = prefix + encoded_source + b'\x00' + b'\x00' * (field_size - len(prefix) - len(encoded_source) - 1)
                            actual = new_table[offset:offset + field_size]
                            if actual != expected:
                                raise AssertionError((filename, 'unmatched fixed string changed', source))
                            counts['untranslated_retained'] += 1
                            continue
                        payload = encode_display(target)
                        capacity = len(raw) - len(prefix)
                        if len(payload) > capacity:
                            target = BUILDER.shorten_static_translation(target, capacity, encode_display)
                            if target is None:
                                if not allow_untranslated:
                                    raise AssertionError((filename, 'fixed string capacity overflow', source))
                                encoded_source = encode_display(source)
                                expected = prefix + encoded_source + b'\x00' + b'\x00' * (field_size - len(prefix) - len(encoded_source) - 1)
                                actual = new_table[offset:offset + field_size]
                                if actual != expected:
                                    raise AssertionError((filename, 'over-capacity fixed string changed', source))
                                counts['over_capacity_retained'] += 1
                                continue
                            payload = encode_display(target)
                            counts['capacity_compacted'] += 1
                        expected = prefix + payload + b'\x00' + b'\x00' * (field_size - len(prefix) - len(payload) - 1)
                        counts['translated'] += 1
                    actual = new_table[offset:offset + field_size]
                    if actual != expected:
                        raise AssertionError((filename, 'fixed visible string differs', source, decode_display(actual.split(b'\x00', 1)[0], mapping)))
            if len(old_table) != len(new_table):
                raise AssertionError((filename, 'fixed table size changed'))
            results[filename] = dict(counts)
        finally:
            original.close()
            candidate.close()
    return results

def main() -> int:
    parser = argparse.ArgumentParser(description='Independently verify a Haruka 6 DX patch candidate.')
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_e2a7a4d244'))
    parser.add_argument('--source', type=Path, default=ROOT / _ptp_config.value('input_e2a7a4d244') / 'resources')
    parser.add_argument('--output', type=Path, default=ROOT / _ptp_config.value('input_e2a7a4d244') / 'candidate' / 'romfs')
    parser.add_argument('--report', type=Path, default=ROOT / _ptp_config.value('input_e2a7a4d244') / 'patch_report.json')
    parser.add_argument('--verification', type=Path, default=ROOT / _ptp_config.value('input_e2a7a4d244') / 'static_verification.json')
    parser.add_argument('--allow-script-expansion', action='store_true', help='disabled: expanded text-record offsets are not verified safe')
    parser.add_argument('--expanded-candidate', action='store_true', help='disabled: expanded script candidates cannot be verified safe')
    args = parser.parse_args()
    if args.allow_script_expansion or args.expanded_candidate:
        parser.error('expanded script candidates cannot pass verification until byte-offset references are proven safe')
    report = json.loads(args.report.read_text(encoding='utf-8'))
    coverage = report.get('script_coverage', {})
    if args.expanded_candidate:
        story_complete = coverage.get('source_messages') == coverage.get('translated_messages') and (not coverage.get('capacity_skips')) and (not coverage.get('macro_alignment_skips')) and (not coverage.get('translation_text_without_native_slot'))
        if not story_complete:
            raise AssertionError(('expanded candidate has incomplete script coverage', coverage))
        if not args.allow_script_expansion:
            raise AssertionError('--expanded-candidate requires --allow-script-expansion')
    elif not coverage.get('complete'):
        raise AssertionError(('script-visible text coverage is incomplete', report.get('script_coverage')))
    files = {}
    for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN'):
        result = report['files'][filename]
        files[filename] = verify_archive(args.source / filename, args.output / filename, result['sha256'], result['changed_entries'])
    common = verify_archive(args.source / 'DATA_CMN.BIN', args.output / 'DATA_CMN.BIN', report['common_archive']['sha256'], report['common_archive']['changed_entries'])
    expected_common_changes = [128, 374, 563, 1363, 1491]
    if common['changed_indices'] != expected_common_changes:
        raise AssertionError(('unexpected common/map resources changed', common['changed_indices']))
    mapping = json.loads((args.output / 'carrier_map.json').read_text(encoding='utf-8'))
    native_symbols_in_carrier_map = [character for character in mapping if BUILDER.is_native_symbol(character)]
    if native_symbols_in_carrier_map:
        raise AssertionError(('native control symbols were remapped to carrier glyphs', native_symbols_in_carrier_map[:20]))
    button_symbols = [chr(codepoint) for codepoint in range(9312, 9332)] + [chr(12967), chr(12968)]
    button_symbol_roundtrips = {symbol: decode_display(symbol.encode('cp932'), {}) == symbol and symbol not in mapping for symbol in button_symbols}
    for symbol, preserved in button_symbol_roundtrips.items():
        if not preserved:
            raise AssertionError(('native button icon CP932 mapping changed', hex(ord(symbol))))
    carrier_map = {int(code, 16): character for character, code in mapping.items()}
    verification = {'archives': files, 'common_archive': common, 'native_button_symbols': {'checked': len(button_symbol_roundtrips), 'cp932_roundtrip_preserved': True, 'excluded_from_carrier_map': True}, 'map_and_numeric_common_resources_unmodified': True, 'embedded_script_archives': verify_embedded_script_archives(args.source, args.output, args.work), 'font': verify_font(args.source / 'DATA_CMN.BIN', args.output / 'DATA_CMN.BIN', args.output, args.work, report), 'dictionary': verify_dictionary(args.source, args.output, args.work, carrier_map), 'name_tables': verify_name_tables(args.source, args.output, args.work, carrier_map, allow_untranslated=args.expanded_candidate), 'story': verify_story(args.source, args.output, args.work, report, files, allow_script_expansion=args.allow_script_expansion), 'runtime_tested': False}
    args.verification.parent.mkdir(parents=True, exist_ok=True)
    args.verification.write_text(json.dumps(verification, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('STATIC VERIFICATION PASS', args.verification, flush=True)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
