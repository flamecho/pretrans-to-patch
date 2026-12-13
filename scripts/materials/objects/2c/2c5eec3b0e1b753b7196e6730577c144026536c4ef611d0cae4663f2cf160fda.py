from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import bisect
import hashlib
import importlib.util
import json
import re
import sqlite3
import struct
import sys
import tempfile
import unicodedata
import zlib
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
sys.path.insert(0, str(TOOLS))
from haruka6_cdar import CDAR, zlib_header
EXTRACTOR_PATH = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts' / 'haruka6_extract.py'
DICTIONARY_PATH = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts' / 'haruka6_dict.py'
if not EXTRACTOR_PATH.is_file():
    EXTRACTOR_PATH = TOOLS / '__pycache__' / 'haruka6_extract.cpython-313.pyc'
if not DICTIONARY_PATH.is_file():
    DICTIONARY_PATH = TOOLS / '__pycache__' / 'haruka6_dict.cpython-313.pyc'
TITLE_ID = '0100F7700CB82000'
NAME_PLACEHOLDER = '霞鹜文楷'
FONT_PAGE_COLUMNS = 34
FONT_PAGE_ROWS = 4
FONT_TILE_SIZE = 60
FONT_TILES_PER_PAGE = FONT_PAGE_COLUMNS * FONT_PAGE_ROWS
FONT_PAGE_COUNT = 54
FONT_FILLED_SIZE = 60
FONT_OUTLINED_SIZE = 47
FONT_FILLED_BASELINE = 31
FONT_OUTLINED_BASELINE = 31
FONT_OUTLINED_SCALE_Y = 0.98
FONT_PACK_HASH = 1087998484
FONT_FILL_HASH = 370495806
FONT_OUTLINE_HASH = 1569746661
DICTIONARY_MAX_WIDTH = 14
DICTIONARY_LABEL_MAX_WIDTH = 10
SOURCE_LAYOUT_WIDTHS = {'dialogue': 19.0, 'dictionary_description': 14.0, 'button_help': 41.0, 'map_target': 21.0, 'system_settings': 20.0}
DICTIONARY_MAP_ENTRIES = {'ORG': 2001, 'PK': 2875}
DICTIONARY_TERM_COUNT = 397
DICTIONARY_TERM_BASE = 483
MESSAGE_CONTEXT_INSTRUCTIONS = 8
NON_DISPLAY_TABLE_STRINGS = {'蒲\\備', '距\\備', '里谷村雨著'}
WRAP_OPENING_PUNCTUATION = set('（《【「『([{“‘')
WRAP_CLOSING_PUNCTUATION = set('，。！？、：；）》】」』)]}”’…')
COMPACTION_REWRITES = _ptp_config.value('compaction_rewrites_cf9c998ea4')
MANUAL_TRANSLATIONS = _ptp_config.value('manual_translations_eb56efbe04')
OVERRIDE_TRANSLATIONS = _ptp_config.value('override_translations_238a9790ba')
SCRIPT_OVERRIDE_SOURCES = _ptp_config.value('script_override_sources_4c083cbb45')

def normalize(text: str) -> str:
    return re.sub('[\\s\\u3000]+', '', unicodedata.normalize('NFKC', text))

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()

def native_font_cell(glyph_index: int) -> tuple[int, int, int]:
    page, cell = divmod(glyph_index, FONT_TILES_PER_PAGE)
    row, column = divmod(cell, FONT_PAGE_COLUMNS)
    x = column * FONT_TILE_SIZE
    y = row * FONT_TILE_SIZE
    return (page, x, y)

def carrier_unicode(code: int) -> int | None:
    try:
        encoded = bytes((code,)) if code <= 255 else bytes((code >> 8, code & 255))
        decoded = encoded.decode('cp932')
    except (UnicodeDecodeError, ValueError):
        return None
    return ord(decoded) if len(decoded) == 1 else None

def is_native_symbol(character: str) -> bool:
    if unicodedata.category(character) not in {'No', 'So'}:
        return False
    try:
        character.encode('cp932')
    except UnicodeEncodeError:
        return False
    return True

def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
EXTRACTOR = load_module('haruka6_extract_for_patch', EXTRACTOR_PATH)

def load_translations(database_path: Path) -> tuple[dict[str, set[str]], dict[str, list[tuple[int, str, str]]]]:
    exact: dict[str, set[str]] = defaultdict(set)
    normalized: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    connection = sqlite3.connect(database_path)
    try:
        for record_id, source, payload in connection.execute('SELECT id, source, machineTrans FROM artificialtrans WHERE source IS NOT NULL ORDER BY id'):
            try:
                translation = json.loads(payload).get('rengong')
            except (TypeError, json.JSONDecodeError):
                continue
            if not translation:
                continue
            exact[source].add(translation)
            normalized[normalize(source)].append((record_id, source, translation))
    finally:
        connection.close()
    return (exact, normalized)

class TranslationResolver:

    def __init__(self, exact: dict[str, set[str]], normalized: dict[str, list[tuple[int, str, str]]]):
        self.exact = exact
        self.normalized = normalized
        self.counts = Counter((translation for records in normalized.values() for _, _, translation in records))

    def resolve(self, source: str) -> tuple[str | None, str]:
        override = OVERRIDE_TRANSLATIONS.get(source) if source in SCRIPT_OVERRIDE_SOURCES else None
        if override is not None:
            return (override, 'reviewed_macro_order_override')
        direct = self.exact.get(source)
        if direct:
            if len(direct) == 1:
                return (next(iter(direct)), 'rengong_exact')
            return (None, 'exact_conflict')
        records = self.normalized.get(normalize(source), [])
        if not records:
            manual = MANUAL_TRANSLATIONS.get(source)
            if manual:
                return (manual, 'manual_context')
            match = re.fullmatch('(札|回想録|配信イベント)([０-９0-9]*)', source)
            if match:
                prefix = _ptp_config.value('text_mapping_59b124c11c')[match.group(1)]
                return (prefix + unicodedata.normalize('NFKC', match.group(2)), 'manual_pattern')
            return (None, 'missing')
        targets = {translation for _, _, translation in records}
        if len(targets) == 1:
            return (next(iter(targets)), 'rengong_normalized')
        ranked = sorted(targets, key=lambda value: (-self.counts[value], len(value), value))
        if len(ranked) > 1 and self.counts[ranked[0]] > self.counts[ranked[1]]:
            return (ranked[0], 'rengong_normalized_frequency_tiebreak')
        if ranked:
            return (ranked[0], 'rengong_normalized_deterministic_tiebreak')
        return (None, 'normalized_conflict')

def resolve_fixed_table_translation(source: str, resolver: TranslationResolver) -> tuple[str | None, str]:
    override = OVERRIDE_TRANSLATIONS.get(source)
    if override is not None:
        return (override, 'reviewed_fixed_field_override')
    target, method = resolver.resolve(source)
    if target is not None:
        return (target, method)
    if source in NON_DISPLAY_TABLE_STRINGS:
        return (None, 'non_display_format')
    return (None, method)

def message_groups(data: bytes) -> list[dict]:
    instructions = EXTRACTOR.walk_safe(data)
    messages: list[dict] = []
    tokens: list[dict] = []
    source_parts: list[str] = []
    last_element = -1

    def flush() -> None:
        nonlocal tokens, source_parts
        if tokens:
            messages.append({'tokens': tokens, 'source': ''.join(source_parts)})
        tokens = []
        source_parts = []

    def has_boundary(index: int) -> bool:
        return any((op == 30 and value == 572786059 for _offset, op, value, _text in instructions[last_element + 1:index]))
    index = 0
    while index < len(instructions):
        offset, op, value, text = instructions[index]
        if text is not None:
            decoded = text.decode('cp932', errors='replace')
            has_close = index + 1 < len(instructions) and instructions[index + 1][1] == 30 and (instructions[index + 1][2] == EXTRACTOR.CLOSE)
            if last_element >= 0 and has_boundary(index):
                flush()
            tokens.append({'kind': 'text', 'offset': offset, 'body': text, 'source': decoded})
            source_parts.append(decoded)
            last_element = index
            if not has_close:
                flush()
            index += 1
            continue
        if op == 30 and value == EXTRACTOR.INS_OP:
            if last_element >= 0 and has_boundary(index):
                flush()
            cursor = index + 1
            pieces: list[tuple[str, int]] = []
            while cursor < len(instructions) and instructions[cursor][3] is None and (cursor < index + 12):
                _offset, next_op, next_value, _text = instructions[cursor]
                if next_op == 30 and next_value == 848300007:
                    pieces.append(('1e', next_value))
                elif next_op == 2 and next_value not in EXTRACTOR.INS_CONSTS:
                    pieces.append(('02', next_value))
                cursor += 1
            for kind, variable in pieces:
                label = EXTRACTOR.VAR_TEXT.get(variable)
                if label is None:
                    label = EXTRACTOR.VAR_PLACEHOLDER
                tokens.append({'kind': 'variable', 'value': variable, 'label': label, 'op_kind': kind, 'offset': offset})
                source_parts.append(label)
            last_element = cursor - 1 if cursor > index + 1 else index
            index = cursor
            continue
        index += 1
    flush()
    return messages

def glossary_description_entry_indices(archive: CDAR, game: str) -> set[int]:
    mapping_data = archive.data(DICTIONARY_MAP_ENTRIES[game])
    if len(mapping_data) < 4:
        raise ValueError((game, 'glossary mapping is truncated'))
    count = struct.unpack_from('<I', mapping_data)[0]
    expected_size = 4 + count * 6
    if len(mapping_data) != expected_size:
        raise ValueError((game, 'glossary mapping size mismatch', len(mapping_data), expected_size))
    hashes = struct.unpack_from(f'<{count}I', mapping_data, 4)
    term_ids = struct.unpack_from(f'<{count}H', mapping_data, 4 + count * 4)
    indices_by_hash: dict[int, list[int]] = defaultdict(list)
    for entry_index, resource_hash in enumerate(archive.hashes):
        indices_by_hash[resource_hash].append(entry_index)
    resolved_terms = set()
    description_indices = set()
    for resource_hash, term_id in zip(hashes, term_ids):
        term_index = term_id - DICTIONARY_TERM_BASE
        if not 0 <= term_index < DICTIONARY_TERM_COUNT:
            continue
        matches = indices_by_hash.get(resource_hash, [])
        if len(matches) != 1:
            raise ValueError((game, 'glossary description hash is not unique', resource_hash, matches))
        resolved_terms.add(term_index)
        description_indices.add(matches[0])
    if resolved_terms != set(range(DICTIONARY_TERM_COUNT)):
        raise ValueError((game, 'glossary term mapping is incomplete', len(resolved_terms)))
    if len(description_indices) != DICTIONARY_TERM_COUNT:
        raise ValueError((game, 'glossary description mapping is not one-to-one', len(description_indices)))
    return description_indices

def is_button_icon(character: str) -> bool:
    codepoint = ord(character)
    return 9312 <= codepoint <= 9331 or 12881 <= codepoint <= 12911 or 12977 <= codepoint <= 12991 or (codepoint in {12967, 12968})

def native_button_symbols(text: str) -> tuple[str, ...]:
    return tuple((character for character in text if is_button_icon(character)))

def message_surface_key(message: dict, instructions: list[tuple[int, int, int, bytes | None]], instruction_indices: dict[int, int], entry_index: int, dictionary_entries: set[int]) -> str:
    if entry_index in dictionary_entries:
        return 'dictionary_description'
    source = message['source']
    if any((is_button_icon(character) for character in source)) or '操作説明' in source:
        return 'button_help'
    if any((marker in source for marker in ('現在の目標', '目標を達成', '目的地', '行き先'))):
        return 'map_target'
    if any((marker in source for marker in ('環境設定', '音量設定', '文字速度', '画面設定', '設定を変更'))):
        return 'system_settings'
    return 'dialogue'

def message_max_width(message: dict, instructions: list[tuple[int, int, int, bytes | None]], instruction_indices: dict[int, int], entry_index: int, dictionary_entries: set[int], source_layout_widths: dict[str, float]) -> float | None:
    key = message_surface_key(message, instructions, instruction_indices, entry_index, dictionary_entries)
    if key == 'dictionary_description':
        return DICTIONARY_MAX_WIDTH
    width = source_layout_widths.get(key)
    return width if width is not None and width >= 10 else None

def visible_messages(data: bytes) -> list[dict]:
    output = []
    for message in message_groups(data):
        source = EXTRACTOR.clean_message(message['source'])
        if not source:
            continue
        if EXTRACTOR.jp_ratio(source) < 0.35 and (not re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', source)):
            continue
        if EXTRACTOR.is_noise(source):
            continue
        visible = dict(message)
        visible['source'] = source
        output.append(visible)
    return output

def read_source_codepoints(source_bytes: bytes) -> set[int]:
    values: set[int] = set()
    index = 0
    while index < len(source_bytes):
        first = source_bytes[index]
        if first == 10:
            index += 1
            continue
        if 129 <= first <= 159 or 224 <= first <= 252:
            if index + 1 < len(source_bytes):
                values.add(first << 8 | source_bytes[index + 1])
                index += 2
                continue
        elif first >= 128:
            values.add(first)
        index += 1
    return values

def table_strings(data: bytes, start: int, end: int) -> list[tuple[int, str, bytes]]:
    output: list[tuple[int, str, bytes]] = []
    seen: set[str] = set()
    index = 0
    end = min(end, len(data))
    while index < end - 1:
        first = data[index]
        if 129 <= first <= 159 or 224 <= first <= 239 or 32 <= first <= 126:
            cursor = index
            chars = []
            valid = True
            while cursor < end:
                value = data[cursor]
                if value == 0:
                    break
                if 129 <= value <= 159 or 224 <= value <= 252:
                    if cursor + 1 >= end:
                        valid = False
                        break
                    try:
                        character = data[cursor:cursor + 2].decode('cp932')
                    except UnicodeError:
                        valid = False
                        break
                    if len(character) != 1:
                        valid = False
                        break
                    chars.append(character)
                    cursor += 2
                elif 32 <= value <= 126:
                    chars.append(chr(value))
                    cursor += 1
                else:
                    valid = False
                    break
            if valid and chars:
                text = ''.join(chars).lstrip(' ')
                if len(text) >= 2 and 32 <= ord(text[0]) <= 126 and (not 32 <= ord(text[1]) <= 126):
                    text = text[1:]
                if EXTRACTOR.jp_ratio(text) >= 0.5 and (not re.match('^[0-9A-Za-z_\\- ]+$', text)) and (text not in seen):
                    original_end = data.find(b'\x00', index, end)
                    if original_end < 0:
                        original_end = cursor
                    output.append((index, text, data[index:original_end]))
                    seen.add(text)
                index = cursor + 1
                continue
        index += 1
    return output

def is_kana_reading(text: str) -> bool:
    return bool(text) and all((character.isspace() or character == '\u3000' or '\u3040' <= character <= 'ヿ' for character in text))

def table_string_prefix(raw: bytes, source: str) -> bytes | None:
    try:
        decoded = raw.decode('cp932')
    except UnicodeDecodeError:
        return None
    stripped = decoded.lstrip(' ')
    leading = decoded[:len(decoded) - len(stripped)]
    if stripped == source:
        prefix = leading
    elif len(stripped) >= 2 and 32 <= ord(stripped[0]) <= 126 and (ord(stripped[1]) > 126) and (stripped[1:] == source):
        prefix = leading + stripped[0]
    else:
        return None
    return prefix.encode('cp932')

def load_dictionary_terms(resolver: TranslationResolver, work: Path) -> tuple[dict[str, dict[str, str]], set[str], dict]:
    audit_path = work / 'dictionary_coverage.json'
    audit = json.loads(audit_path.read_text(encoding='utf-8'))
    by_game: dict[str, dict[str, str]] = {'main': {}, 'fd': {}}
    labels: set[str] = set()
    counts = Counter()
    for item in audit['terms']:
        game = 'main' if item['game'].startswith('main_') else 'fd'
        source = f"【{item['term']}】{item['description']}"
        target, method = resolver.resolve(source)
        if target is None:
            counts['untranslated_full_entries'] += 1
            continue
        match = re.match('【([^】]+)】(.*)', target, flags=re.S)
        if not match:
            counts['bad_full_translation_format'] += 1
            continue
        term = item['term']
        translated_term = match.group(1)
        previous = by_game[game].get(term)
        if previous is not None and previous != translated_term:
            counts['term_label_conflict'] += 1
            continue
        by_game[game][term] = translated_term
        labels.add(translated_term)
        counts[method] += 1
    return (by_game, labels, dict(counts))

def update_term_table(blob: bytearray, labels: dict[str, str], encode_display) -> dict:
    anchor = blob.rfind('ダリウス'.encode('cp932'))
    if anchor < 4:
        return {'entries': 0, 'updated': 0, 'too_long': 0, 'missing': len(labels)}
    base = anchor - 4
    updated = too_long = ruby_readings_cleared = 0
    matched_sources = set()
    for record_id in range(1200):
        record_offset = base - 64 + record_id * 64
        if record_offset + 64 > len(blob):
            break
        current = bytes(blob[record_offset + 4:record_offset + 24]).split(b'\x00', 1)[0]
        if not current:
            continue
        try:
            source = current.decode('cp932')
        except UnicodeError:
            continue
        target = labels.get(source)
        if target is None:
            continue
        matched_sources.add(source)
        reading_start = record_offset + 24
        reading_end = record_offset + 44
        if any(blob[reading_start:reading_end]):
            blob[reading_start:reading_end] = b'\x00' * (reading_end - reading_start)
            ruby_readings_cleared += 1
        encoded = encode_display(target)
        if len(encoded) > 20:
            too_long += 1
            continue
        start = record_offset + 4
        field_size = 20
        blob[start:start + field_size] = encoded + b'\x00' + b'\x00' * (field_size - len(encoded) - 1)
        updated += 1
    return {'source_labels': len(labels), 'unique_labels': len(set(labels.values())), 'updated_records': updated, 'too_long': too_long, 'missing_sources': len(labels) - len(matched_sources), 'ruby_readings_cleared': ruby_readings_cleared}

def dictionary_term_label_ranges(blob: bytes) -> tuple[tuple[int, int], ...]:
    anchor = blob.rfind('ダリウス'.encode('cp932'))
    if anchor < 4:
        raise ValueError('glossary label-table anchor missing')
    base = anchor - 4
    ranges = []
    for record_id in range(1200):
        record_offset = base - 64 + record_id * 64
        if record_offset + 64 > len(blob):
            break
        if blob[record_offset + 4:record_offset + 24].split(b'\x00', 1)[0]:
            ranges.append((record_offset + 4, record_offset + 24))
    return tuple(ranges)

class CDARBuilder:

    def __init__(self, archive: CDAR):
        self.archive = archive
        self.replacements: dict[int, bytes] = {}
        self.raw_sizes: dict[int, int] = {}

    def replace(self, index: int, data: bytes) -> None:
        raw = self.archive.raw(index)
        compressed = zlib_header(raw)
        self.replacements[index] = zlib.compress(data, level=9) if compressed else data
        self.raw_sizes[index] = len(data)

    def write(self, path: Path) -> dict:
        archive = self.archive
        table_offset = archive.base
        table_end = table_offset + archive.count * 12
        data_offset = table_end + 15 & ~15
        offsets: list[tuple[int, int, int]] = []
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('wb') as out:
            out.write(archive._read(0, table_offset))
            out.write(b'\x00' * (data_offset - table_offset))
            out.seek(data_offset)
            for index, (old_offset, old_raw_size, old_size) in enumerate(archive.entries):
                out_offset = out.tell()
                if index in self.replacements:
                    payload = self.replacements[index]
                    out.write(payload)
                    raw_size = self.raw_sizes[index]
                    stored_size = len(payload)
                else:
                    archive.f.seek(old_offset)
                    remaining = old_size
                    while remaining:
                        chunk = archive.f.read(min(8 << 20, remaining))
                        if not chunk:
                            raise EOFError((index, remaining))
                        out.write(chunk)
                        remaining -= len(chunk)
                    raw_size = old_raw_size
                    stored_size = old_size
                offsets.append((out_offset, raw_size, stored_size))
                padding = -out.tell() & 15
                if padding:
                    out.write(b'\x00' * padding)
            end = out.tell()
            out.seek(table_offset)
            for entry in offsets:
                out.write(struct.pack('<III', *entry))
            out.seek(end)
        return {'bytes': path.stat().st_size, 'sha256': sha256(path), 'changed_entries': len(self.replacements)}

def unique_member_index(archive: CDAR, resource_hash: int) -> int:
    matches = [index for index, value in enumerate(archive.hashes) if value == resource_hash]
    if len(matches) != 1:
        raise ValueError(('expected one CDAR resource', hex(resource_hash), matches))
    return matches[0]

def patch_nested_font_archive(work: Path, common_archive: CDAR, common_builder: CDARBuilder, atlas: FontAtlas) -> dict:
    parent_index = unique_member_index(common_archive, FONT_PACK_HASH)
    original_nested = common_archive.data(parent_index)
    with tempfile.TemporaryDirectory(prefix='haruka6_font_pack_', dir=work) as temp_name:
        temp_dir = Path(temp_name)
        source_path = temp_dir / 'source.cdar'
        output_path = temp_dir / 'patched.cdar'
        source_path.write_bytes(original_nested)
        nested_archive = CDAR(source_path)
        nested_builder = CDARBuilder(nested_archive)
        bank_report = {}
        try:
            for resource_hash, label in ((FONT_FILL_HASH, 'fill'), (FONT_OUTLINE_HASH, 'outline')):
                index = unique_member_index(nested_archive, resource_hash)
                original = nested_archive.data(index)
                patched = atlas._patch_bank(original, outlined=label == 'outline')
                nested_builder.replace(index, patched)
                bank_report[label] = {'member': index, 'resource_hash': f'{resource_hash:08X}', 'original_bytes': len(original), 'patched_bytes': len(patched), 'sha256': hashlib.sha256(patched).hexdigest()}
            nested_result = nested_builder.write(output_path)
            patched_nested = output_path.read_bytes()
        finally:
            nested_archive.close()
    common_builder.replace(parent_index, patched_nested)
    return {'parent_member': parent_index, 'parent_resource_hash': f'{FONT_PACK_HASH:08X}', 'original_bytes': len(original_nested), 'patched_bytes': len(patched_nested), 'sha256': nested_result['sha256'], 'changed_members': nested_result['changed_entries'], 'banks': bank_report}

def patch_embedded_script_archives(work: Path, source_dir: Path, output_dir: Path, common_archive: CDAR, common_builder: CDARBuilder) -> dict[str, dict]:
    results = {}
    with tempfile.TemporaryDirectory(prefix='haruka6_nested_', dir=work) as temp_name:
        temp_dir = Path(temp_name)
        for nested_index, game, filename in ((1363, 'ORG', 'DATA_ORG.BIN'), (1491, 'PK', 'DATA_PK.BIN')):
            source_root = CDAR(source_dir / filename)
            candidate_root = CDAR(output_dir / filename)
            nested_path = temp_dir / f'source_{nested_index}.cdar'
            nested_path.write_bytes(common_archive.data(nested_index))
            nested_archive = CDAR(nested_path)
            nested_builder = CDARBuilder(nested_archive)
            source_by_hash: dict[int, list[int]] = defaultdict(list)
            candidate_by_hash: dict[int, list[int]] = defaultdict(list)
            for index, value in enumerate(source_root.hashes):
                source_by_hash[value].append(index)
            for index, value in enumerate(candidate_root.hashes):
                candidate_by_hash[value].append(index)
            mapped = 0
            unmatched = 0
            for index, value in enumerate(nested_archive.hashes):
                source_matches = source_by_hash.get(value, [])
                candidate_matches = candidate_by_hash.get(value, [])
                if not source_matches:
                    unmatched += 1
                    continue
                if len(source_matches) != 1 or len(candidate_matches) != 1:
                    raise AssertionError(('ambiguous nested resource hash', nested_index, value))
                source_index = source_matches[0]
                candidate_index = candidate_matches[0]
                source_data = source_root.data(source_index)
                nested_data = nested_archive.data(index)
                if nested_data != source_data:
                    raise AssertionError(('nested source resource differs', nested_index, index, filename, source_index))
                candidate_data = candidate_root.data(candidate_index)
                if candidate_data != source_data:
                    nested_builder.replace(index, candidate_data)
                mapped += 1
            if mapped + unmatched != nested_archive.count:
                raise AssertionError(('nested archive map is incomplete', nested_index, mapped, unmatched))
            patched_path = temp_dir / f'candidate_{nested_index}.cdar'
            archive_result = nested_builder.write(patched_path)
            common_builder.replace(nested_index, patched_path.read_bytes())
            results[str(nested_index)] = {'game': game, 'mapped_entries': mapped, 'unmatched_entries_preserved': unmatched, 'changed_entries': archive_result['changed_entries'], 'sha256': archive_result['sha256']}
            nested_archive.close()
            source_root.close()
            candidate_root.close()
    return results

class FontAtlas:

    def __init__(self, work: Path, carrier_codes: dict[str, int], translations: set[str], static_codes: tuple[int, ...]):
        sys.path.insert(0, str(work / 'pillow_pkg'))
        from PIL import Image, ImageDraw, ImageFont
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageFont = ImageFont
        self.work = work
        self.carrier_codes = carrier_codes
        self.characters = translations
        self.static_codes = static_codes
        self.font_path = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
        self.large_font = ImageFont.truetype(str(self.font_path), FONT_FILLED_SIZE)
        self.medium_font = ImageFont.truetype(str(self.font_path), FONT_OUTLINED_SIZE)
        self.render_fonts = {FONT_FILLED_SIZE: ImageFont.truetype(str(self.font_path), FONT_FILLED_SIZE * 3), FONT_OUTLINED_SIZE: ImageFont.truetype(str(self.font_path), FONT_OUTLINED_SIZE * 3)}
        self.cache: dict[str, tuple] = {}
        self.pillow_version = getattr(Image, '__version__', 'unknown')

    def _render(self, character: str, font, baseline: int):
        scale = 3
        size = FONT_TILE_SIZE * scale
        mask = self.Image.new('L', (size, size), 0)
        drawing = self.ImageDraw.Draw(mask)
        scaled_font = self.render_fonts[font.size]
        drawing.text((FONT_TILE_SIZE * scale // 2, baseline * scale), character, font=scaled_font, fill=255, anchor='mm', stroke_width=0)
        if font.size == FONT_OUTLINED_SIZE:
            scaled_height = round(size * FONT_OUTLINED_SCALE_Y)
            compressed = mask.resize((size, scaled_height), self.Image.Resampling.LANCZOS)
            centered = self.Image.new('L', (size, size), 0)
            centered.paste(compressed, (0, (size - scaled_height) // 2))
            mask = centered
        return mask.resize((FONT_TILE_SIZE, FONT_TILE_SIZE), self.Image.Resampling.LANCZOS)

    def masks(self, character: str) -> tuple[Image.Image, Image.Image]:
        if character in self.cache:
            return self.cache[character]
        base = self._render(character, self.large_font, baseline=FONT_FILLED_BASELINE)
        large = base
        medium = self._render(character, self.medium_font, baseline=FONT_OUTLINED_BASELINE)
        if large.getbbox() is None:
            raise ValueError(f'LXGW WenKai has no glyph for U+{ord(character):04X}')
        self.cache[character] = (large, medium)
        return (large, medium)

    @staticmethod
    def _alpha_block(values: list[int]) -> bytes:
        maximum = max(values)
        minimum = min(values)
        if maximum > minimum:
            palette = [maximum, minimum]
            palette.extend((((7 - index) * maximum + index * minimum + 3) // 7 for index in range(1, 7)))
        else:
            palette = [maximum, minimum, (4 * maximum + minimum + 2) // 5, (3 * maximum + 2 * minimum + 2) // 5, (2 * maximum + 3 * minimum + 2) // 5, (maximum + 4 * minimum + 2) // 5, 0, 255]
        packed = 0
        for index, value in enumerate(values):
            palette_index = min(range(8), key=lambda candidate: (palette[candidate] - value) ** 2)
            packed |= palette_index << index * 3
        return bytes((maximum, minimum)) + packed.to_bytes(6, 'little')

    @classmethod
    def _patch_mask(cls, payload: bytearray, width: int, x: int, y: int, mask: Image.Image) -> None:
        pixels = mask.load()
        block_columns = width // 4
        mask_width, mask_height = mask.size
        first_block_x = x // 4
        last_block_x = (x + mask_width - 1) // 4
        first_block_y = y // 4
        last_block_y = (y + mask_height - 1) // 4
        for block_y in range(first_block_y, last_block_y + 1):
            for block_x in range(first_block_x, last_block_x + 1):
                block_index = block_y * block_columns + block_x
                start = block_index * 16
                encoded_alpha = payload[start:start + 8]
                alpha0, alpha1 = encoded_alpha[:2]
                if alpha0 > alpha1:
                    palette = (alpha0, alpha1) + tuple((((7 - index) * alpha0 + index * alpha1) // 7 for index in range(1, 7)))
                else:
                    palette = (alpha0, alpha1, (4 * alpha0 + alpha1) // 5, (3 * alpha0 + 2 * alpha1) // 5, (2 * alpha0 + 3 * alpha1) // 5, (alpha0 + 4 * alpha1) // 5, 0, 255)
                selectors = int.from_bytes(encoded_alpha[2:], 'little')
                values = [palette[selectors >> pixel * 3 & 7] for pixel in range(16)]
                for dy in range(4):
                    for dx in range(4):
                        target_x = block_x * 4 + dx - x
                        target_y = block_y * 4 + dy - y
                        if 0 <= target_x < mask_width and 0 <= target_y < mask_height:
                            values[dy * 4 + dx] = pixels[target_x, target_y]
                payload[start:start + 8] = cls._alpha_block(values)

    def _patch_bank(self, data: bytes, outlined: bool) -> bytes:
        output = bytearray(data)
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
            payload_size = next_position - payload_start
            if index < 54 and (data[position + 1] != 91 or (width, height, payload_size) != (2048, 256, 524288)):
                raise ValueError(('unexpected font page', index, width, height, payload_size))
            textures.append((payload_start, payload_size, width, height))
        page_buffers = [bytearray(data[start:start + size]) for start, size, _width, _height in textures[:54]]
        for character in sorted(self.characters):
            carrier = self.carrier_codes[character]
            glyph_index = bisect.bisect_left(self.static_codes, carrier)
            if glyph_index >= len(self.static_codes) or self.static_codes[glyph_index] != carrier:
                raise ValueError(('carrier absent from main.nso font map', character, hex(carrier)))
            page, x, y = native_font_cell(glyph_index)
            if page >= 54:
                raise ValueError((character, glyph_index, page))
            large, medium = self.masks(character)
            mask = medium if outlined else large
            _payload_start, _payload_size, width, _height = textures[page]
            payload = page_buffers[page]
            self._patch_mask(payload, width, x, y, mask)
        for page, (payload_start, payload_size, _width, _height) in enumerate(textures[:54]):
            output[payload_start:payload_start + payload_size] = page_buffers[page]
        return bytes(output)

def split_target_by_macros(message: dict, target: str) -> tuple[list[str] | None, list[list[dict]]]:
    source = message['source']
    macro_tokens = [token for token in message['tokens'] if token['kind'] == 'variable']
    if not macro_tokens:
        return ([EXTRACTOR.clean_message(target)], [[token for token in message['tokens'] if token['kind'] == 'text']])

    def label_candidates(label: str) -> tuple[str, ...]:
        if label == '高塚':
            return ('高塚', '高冢')
        if label == '高塚梓':
            return ('高塚梓', '高冢梓')
        if label == '高塚梓':
            return ('高塚梓', '高冢梓')
        if label == '梓':
            return ('梓', '你', '您')
        if len(label) > 1 and label.endswith('梓') and label.startswith('高塚'):
            return (label, '高冢梓')
        return (label,)
    candidates_by_macro: list[list[tuple[int, int, str]]] = []
    expected_by_macro: list[float] = []
    source_cursor = target_cursor = 0
    for token in message['tokens']:
        if token['kind'] == 'text':
            source_cursor += len(EXTRACTOR.clean_message(token['source']))
            continue
        label = token['label']
        occurrences: list[tuple[int, int, str]] = []
        for candidate in label_candidates(label):
            start = 0
            while True:
                found = target.find(candidate, start)
                if found < 0:
                    break
                end = found + len(candidate)
                occurrences.append((found, end, candidate))
                start = found + 1
        if not occurrences:
            return (None, [])
        expected = source_cursor / max(1, len(source)) * len(target)
        candidates_by_macro.append(occurrences)
        expected_by_macro.append(expected)
        source_cursor += len(label)
    states: list[tuple[float, tuple[tuple[int, int], ...]]] = []
    for candidate_index, candidate in enumerate(candidates_by_macro[0]):
        states.append((abs(candidate[0] - expected_by_macro[0]), ((candidate[0], candidate[1]),)))
    for macro_index in range(1, len(candidates_by_macro)):
        next_states = []
        for candidate in candidates_by_macro[macro_index]:
            prior_options = [state for state in states if state[1][-1][1] <= candidate[0]]
            if not prior_options:
                continue
            prior = min(prior_options, key=lambda state: (state[0], state[1]))
            next_states.append((prior[0] + abs(candidate[0] - expected_by_macro[macro_index]), prior[1] + ((candidate[0], candidate[1]),)))
        states = next_states
        if not states:
            return (None, [])
    positions = list(min(states, key=lambda state: (state[0], state[1]))[1])
    segments = []
    text_slots = []
    token_cursor = 0
    for token in message['tokens']:
        if token['kind'] == 'text':
            text_slots.append(token)
        else:
            segments.append(text_slots)
            text_slots = []
    segments.append(text_slots)
    parts = []
    cursor = 0
    for start, end in positions:
        parts.append(EXTRACTOR.clean_message(target[cursor:start]))
        cursor = end
    parts.append(EXTRACTOR.clean_message(target[cursor:]))
    if len(parts) != len(segments):
        return (None, [])
    return (parts, segments)

def chunk_encoded(encoded: bytes, capacity: int) -> tuple[bytes, bytes]:
    if len(encoded) <= capacity:
        return (encoded, b'')
    raise ValueError((len(encoded), capacity))

def display_cell_width(character: str) -> float:
    if unicodedata.category(character) in {'Mn', 'Me', 'Cf'}:
        return 0
    return 0.5 if unicodedata.east_asian_width(character) in {'Na', 'H'} else 1

def display_text_width(text: str) -> float:
    return sum((display_cell_width(character) for character in text))

def wrap_display_text(text: str, max_width: float, protected_texts: list[str] | None=None) -> str:
    protected_texts = protected_texts or []
    output = []
    for paragraph in text.split('\n'):
        if display_text_width(paragraph) <= max_width:
            output.append(paragraph)
            continue
        protected_spans = []
        for protected in protected_texts:
            if protected and paragraph.count(protected) == 1:
                start = paragraph.index(protected)
                protected_spans.append((start, start + len(protected)))
        start = 0
        while start < len(paragraph):
            cursor = start
            width = 0.0
            while cursor < len(paragraph) and width + display_cell_width(paragraph[cursor]) <= max_width:
                width += display_cell_width(paragraph[cursor])
                cursor += 1
            if cursor == len(paragraph):
                output.append(paragraph[start:])
                break
            boundary = cursor
            for span_start, span_end in protected_spans:
                if span_start < boundary < span_end:
                    protected_width = display_text_width(paragraph[span_start:span_end])
                    if span_start > start:
                        boundary = span_start
                    elif protected_width <= max_width:
                        boundary = span_end
                    break
            if boundary < len(paragraph) and paragraph[boundary] in WRAP_CLOSING_PUNCTUATION and (boundary > start):
                boundary -= 1
            while boundary > start and paragraph[boundary - 1] in WRAP_OPENING_PUNCTUATION:
                boundary -= 1
            if boundary <= start:
                boundary = cursor
            output.append(paragraph[start:boundary])
            start = boundary
    return '\n'.join(output)

def allocate_translation_part(part: str, slots: list[dict], encode_display, resolver: TranslationResolver | None=None, term_labels: dict[str, str] | None=None, max_width: float | None=None, preserve_slot_capacity: bool=True) -> tuple[list[tuple[dict, bytes]], int]:
    if not slots:
        return ([], 0)
    term_labels = term_labels or {}
    if max_width is not None:
        protected_targets = []
        for slot in slots:
            raw_source = slot['source']
            source = EXTRACTOR.clean_message(raw_source).strip()
            if len(source) < 2 or '\n' in source:
                continue
            target = term_labels.get(source)
            if target is None and resolver is not None and (raw_source == source):
                target, _method = resolver.resolve(source)
            if target and target != source and (target != part) and (part.count(target) == 1) and (display_text_width(target) <= max_width):
                protected_targets.append(target)
        part = wrap_display_text(part, max_width, protected_targets)
    if len(slots) == 1:
        encoded = encode_display(part.rstrip(' '))
        slot = slots[0]
        padding = b' ' * max(0, len(slot['body']) - len(encoded)) if preserve_slot_capacity else b''
        return ([(slot, encoded + padding)], 0)
    characters = list(part)
    weights = [len(EXTRACTOR.clean_message(slot['source'])) for slot in slots]
    if not sum(weights):
        weights = [1] * len(slots)

    def distribute(text: str, selected_slots: list[dict]) -> list[str]:
        if not selected_slots:
            return []
        capacities = [len(slot['body']) for slot in selected_slots]
        character_bytes = [len(encode_display(character)) for character in text]
        total_bytes = sum(character_bytes)
        total_capacity = sum(capacities)
        if total_capacity == 0:
            return [''] * len(selected_slots)
        chunks: list[str] = []
        consumed_bytes = 0
        text_start = 0
        cumulative_capacity = 0
        for slot_index, capacity in enumerate(capacities[:-1]):
            cumulative_capacity += capacity
            desired = total_bytes * cumulative_capacity / total_capacity
            future_capacity = sum(capacities[slot_index + 1:])
            lower = max(0, total_bytes - consumed_bytes - future_capacity)
            upper = min(capacity, total_bytes - consumed_bytes)
            boundary_bytes = 0
            best_offset = text_start
            best_score = float('inf')
            for character_index in range(text_start, len(text)):
                boundary_bytes += character_bytes[character_index]
                if boundary_bytes > upper:
                    break
                if boundary_bytes < lower:
                    continue
                score = abs(consumed_bytes + boundary_bytes - desired)
                if score < best_score:
                    best_score = score
                    best_offset = character_index + 1
            if lower > upper:
                boundary_bytes = 0
                best_offset = text_start
                for character_index in range(text_start, len(text)):
                    boundary_bytes += character_bytes[character_index]
                    if boundary_bytes > upper:
                        break
                    best_offset = character_index + 1
            chosen_bytes = sum(character_bytes[text_start:best_offset])
            chunks.append(text[text_start:best_offset])
            text_start = best_offset
            consumed_bytes += chosen_bytes
        chunks.append(text[text_start:])
        return chunks
    anchors: list[tuple[int, int, int, str]] = []
    for slot_index, slot in enumerate(slots):
        raw_source = slot['source']
        source = EXTRACTOR.clean_message(raw_source).strip()
        if len(source) < 2 or '\n' in source:
            continue
        target = term_labels.get(source)
        if target is None and resolver is not None and (raw_source == source):
            target, _method = resolver.resolve(source)
        if not target or target == source or len(target) < 2:
            continue
        first = part.find(target)
        if first < 0 or part.find(target, first + 1) >= 0:
            continue
        anchors.append((slot_index, first, first + len(target), target))
    selected: list[tuple[int, int, int, str]] = []
    prior_slot = -1
    prior_end = -1
    for anchor in anchors:
        slot_index, start, end, _target = anchor
        if slot_index > prior_slot and start >= prior_end:
            selected.append(anchor)
            prior_slot = slot_index
            prior_end = end
    chunks: list[str] = []
    slot_cursor = 0
    text_cursor = 0
    for slot_index, start, end, target in selected:
        chunks.extend(distribute(part[text_cursor:start], slots[slot_cursor:slot_index]))
        chunks.append(target)
        slot_cursor = slot_index + 1
        text_cursor = end
    chunks.extend(distribute(part[text_cursor:], slots[slot_cursor:]))
    if len(chunks) != len(slots):
        chunks = distribute(''.join(characters), slots)
        selected = []
    output = []
    for slot, chunk in zip(slots, chunks):
        encoded = encode_display(chunk.rstrip(' '))
        padding = b' ' * max(0, len(slot['body']) - len(encoded)) if preserve_slot_capacity else b''
        output.append((slot, encoded + padding))
    return (output, len(selected))

def allocate_message_translation(message: dict, translation: str, encode_display, resolver: TranslationResolver, term_labels: dict[str, str], max_width: float | None, allow_compaction: bool=True, preserve_slot_capacity: bool=True) -> tuple[str, list[tuple[dict, bytes]], int, int, int]:
    current = translation
    compaction_count = 0
    seen_candidates = {current}
    protected_targets = set()
    for token in message['tokens']:
        if token['kind'] != 'text':
            continue
        source = EXTRACTOR.clean_message(token['source']).strip()
        target = term_labels.get(source)
        if target and current.count(target) == 1:
            protected_targets.add(target)

    def evaluate(candidate: str) -> tuple[int, list[tuple[dict, bytes]], int]:
        parts, segments = split_target_by_macros(message, candidate)
        if parts is None:
            return (1 << 30, [], 0)
        overrun = 0
        replacements: list[tuple[dict, bytes]] = []
        anchors = 0
        for part, slots in zip(parts, segments):
            if not slots:
                if part:
                    encoded = encode_display(part)
                    overrun += max(1, len(encoded))
                continue
            allocated, anchor_count = allocate_translation_part(part, slots, encode_display, resolver, term_labels, max_width, preserve_slot_capacity)
            anchors += anchor_count
            for slot, payload in allocated:
                overrun += max(0, len(payload) - len(slot['body']))
                replacements.append((slot, payload))
        return (overrun, replacements, anchors)
    overrun, replacements, anchors = evaluate(current)
    if overrun == 0:
        return (current, replacements, anchors, compaction_count, 0)
    if not allow_compaction:
        return (current, replacements, anchors, compaction_count, overrun)
    for _ in range(48):
        candidates = []
        for rule_index, (old, new) in enumerate(COMPACTION_REWRITES):
            start = 0
            while True:
                position = current.find(old, start)
                if position < 0:
                    break
                candidate = current[:position] + new + current[position + len(old):]
                start = position + len(old)
                if candidate == current:
                    continue
                if candidate in seen_candidates:
                    continue
                if any((candidate.count(target) != current.count(target) for target in protected_targets)):
                    continue
                candidate_overrun, candidate_replacements, candidate_anchors = evaluate(candidate)
                if candidate_overrun <= overrun:
                    candidates.append((candidate_overrun, rule_index, len(current) - len(candidate), candidate, candidate_replacements, candidate_anchors))
                    if candidate_overrun == 0:
                        break
            if candidates and candidates[-1][0] == 0:
                break
        if not candidates or candidates[-1][0] > 0:
            for punctuation in ('？', '。', '！'):
                position = current.rfind(punctuation)
                if position < 0 or current[position + 1:].strip('」』）】"\'’” '):
                    continue
                candidate = current[:position] + current[position + len(punctuation):]
                candidate_overrun, candidate_replacements, candidate_anchors = evaluate(candidate)
                if candidate not in seen_candidates and candidate_overrun <= overrun:
                    candidates.append((candidate_overrun, len(COMPACTION_REWRITES), 1, candidate, candidate_replacements, candidate_anchors))
        if not candidates:
            break
        overrun, _rule_index, _removed, current, replacements, anchors = min(candidates, key=lambda item: (item[0], item[1], item[2], item[3]))
        seen_candidates.add(current)
        compaction_count += 1
        if overrun == 0:
            break
    return (current, replacements, anchors, compaction_count, overrun)

def shorten_static_translation(text: str, capacity: int, encode_display) -> str | None:
    current = text
    seen = {current}
    for _ in range(64):
        if len(encode_display(current)) <= capacity:
            return current
        candidates = []
        static_rules = COMPACTION_REWRITES + (('的', ''),)
        for rule_index, (old, new) in enumerate(static_rules):
            start = 0
            while True:
                position = current.find(old, start)
                if position < 0:
                    break
                candidate = current[:position] + new + current[position + len(old):]
                start = position + len(old)
                if candidate in seen or candidate == current:
                    continue
                if old == '的' and (position == 0 or current[position - 1] in '我你他她它们' or position + 1 == len(current) or (current[position + 1] in '我你他她它们')):
                    continue
                candidate_bytes = len(encode_display(candidate))
                current_bytes = len(encode_display(current))
                if candidate_bytes < current_bytes:
                    candidates.append((candidate_bytes, rule_index, candidate))
        if not candidates:
            return None
        current = min(candidates)[2]
        seen.add(current)
    return current if len(encode_display(current)) <= capacity else None

def encode_text_record(body: bytes) -> bytes:
    length = len(body) + 1
    if length > 65535:
        raise ValueError(('translated text record exceeds u16 length', length))
    return b'\x04' + struct.pack('<H', length) + body + b'\x00' + bytes.fromhex('1ef907874c')

def rewrite_text_records(data: bytes, replacements: dict[int, bytes], insertions: dict[int, bytes] | None=None) -> bytes:
    output = bytearray()
    cursor = 0
    insertions = insertions or {}
    for offset in sorted(set(replacements) | set(insertions)):
        if offset < cursor or offset > len(data):
            raise ValueError(('invalid text replacement offset', offset))
        output.extend(data[cursor:offset])
        output.extend(insertions.get(offset, b''))
        if offset not in replacements:
            cursor = offset
            continue
        body = replacements[offset]
        if offset + 3 > len(data) or data[offset] != 4:
            raise ValueError(('invalid text replacement offset', offset))
        old_length = struct.unpack_from('<H', data, offset + 1)[0]
        old_end = offset + 3 + old_length
        if old_length < 1 or old_end > len(data) or data[old_end - 1] != 0:
            raise ValueError(('invalid original text record', offset, old_length))
        new_length = len(body) + 1
        if new_length > 65535:
            raise ValueError(('translated text record exceeds u16 length', offset, new_length))
        output.append(data[offset])
        output.extend(struct.pack('<H', new_length))
        output.extend(body)
        output.append(0)
        cursor = old_end
    output.extend(data[cursor:])
    return bytes(output)

def build_translation_assets(work: Path, database_path: Path, source_dir: Path, output_dir: Path, log: list[dict], allow_overflow: bool=False) -> dict:
    if allow_overflow:
        raise ValueError('script text-record expansion is disabled until all byte-offset references are proven safe')
    resolver = TranslationResolver(*load_translations(database_path))
    source_layout_widths = SOURCE_LAYOUT_WIDTHS
    dictionary_terms, dictionary_labels, dictionary_stats = load_dictionary_terms(resolver, work)
    dictionary_audit = json.loads((work / 'dictionary_coverage.json').read_text(encoding='utf-8'))
    target_texts: set[str] = set()
    plan_stats = Counter()
    source_layout_surface_counts = Counter()
    source_char_codes: set[int] = set()
    for game, filename in (('ORG', 'DATA_ORG.BIN'), ('PK', 'DATA_PK.BIN')):
        archive = CDAR(source_dir / filename)
        dictionary_entries = glossary_description_entry_indices(archive, game)
        try:
            extracted_lines = []
            for entry_index in range(archive.count):
                head = archive.peek(entry_index, 4)
                if head in (b'GT1G', b'KTSS', b'CDAR') or head[:2] == b'PK':
                    continue
                try:
                    data = archive.data(entry_index)
                except Exception:
                    continue
                for _offset, _op, _value, text in EXTRACTOR.walk_safe(data):
                    if text is not None:
                        source_char_codes.update(read_source_codepoints(text))
                for message in visible_messages(data):
                    extracted_lines.append(message['source'])
                    surface = message_surface_key(message, (), {}, entry_index, dictionary_entries)
                    source_layout_surface_counts[surface] += 1
                    translated, method = resolver.resolve(message['source'])
                    if translated is None:
                        plan_stats['untranslated_groups'] += 1
                        plan_stats[method] += 1
                        continue
                    translated_parts, _translated_segments = split_target_by_macros(message, translated)
                    if translated_parts is None:
                        plan_stats['macro_alignment_skips'] += 1
                        continue
                    for part in translated_parts:
                        target_texts.update((character for character in part if ord(character) >= 128))
                        for old, new in COMPACTION_REWRITES:
                            if old in part:
                                target_texts.update((character for character in new if ord(character) >= 128))
                    plan_stats[method] += 1
            expected_path = work / f'{filename}.extracted.txt'
            expected_lines = expected_path.read_text(encoding='utf-8-sig').splitlines()
            if extracted_lines != expected_lines:
                raise AssertionError((game, len(extracted_lines), len(expected_lines), extracted_lines[:3], expected_lines[:3]))
            log.append({'event': 'source_reextraction_matches_existing', 'game': game, 'lines': len(extracted_lines)})
        finally:
            archive.close()
    for item in dictionary_audit['terms']:
        source_char_codes.update(read_source_codepoints(item['term'].encode('cp932')))
    for values in dictionary_terms.values():
        target_texts.update((character for value in values.values() for character in value if ord(character) >= 128))
    for game, filename in (('ORG', 'DATA_ORG.BIN'), ('PK', 'DATA_PK.BIN')):
        archive = CDAR(source_dir / filename)
        term_index = 914 if game == 'ORG' else 1302
        data = archive.data(term_index)
        ranges = ((0, 1024), (2048, 102336), (127616, 185092)) if game == 'ORG' else ((0, 1024), (2048, 126976), (159744, 226432))
        for start, end in ranges:
            for _offset, source, raw in table_strings(data, start, end):
                source_char_codes.update(read_source_codepoints(raw))
                target, _method = resolve_fixed_table_translation(source, resolver)
                if target:
                    target_texts.update((character for character in target if ord(character) >= 128))
                    for old, new in COMPACTION_REWRITES:
                        if old in target:
                            target_texts.update((character for character in new if ord(character) >= 128))
        archive.close()
    native_symbols = {character for character in target_texts if is_native_symbol(character)}
    target_texts.difference_update(native_symbols)
    main = (work / 'main.flat').read_bytes()
    table_pointer = struct.unpack_from('<Q', main, 7480424)[0]
    static_codes = struct.unpack_from('<7294H', main, table_pointer)
    if not all((left < right for left, right in zip(static_codes, static_codes[1:]))):
        raise ValueError('main font lookup table is not sorted')
    available_codes = []
    for code in static_codes:
        if code < 33024 or code in source_char_codes or carrier_unicode(code) is None:
            continue
        available_codes.append(code)
    if len(target_texts) > len(available_codes):
        raise ValueError(('not enough unused glyph slots', len(target_texts), len(available_codes)))
    carrier_codes = dict(zip(sorted(target_texts), available_codes))
    carrier_indices = {character: bisect.bisect_left(static_codes, code) for character, code in carrier_codes.items()}
    if len(set(carrier_indices.values())) != len(target_texts):
        raise ValueError('carrier characters do not have unique native CP932 glyph indices')
    if any((index >= FONT_PAGE_COUNT * FONT_TILES_PER_PAGE for index in carrier_indices.values())):
        raise ValueError('carrier character exceeds native CP932 glyph atlas capacity')
    log.append({'event': 'font_carriers_allocated', 'source_codepoints': len(source_char_codes), 'unused_cp932_codes': len(available_codes), 'translated_codepoints': len(target_texts), 'font_table_entries': len(static_codes), 'native_cp932_carrier_entries': len(carrier_indices), 'native_glyph_index_range': [min(carrier_indices.values()), max(carrier_indices.values())], 'font_table_pointer': hex(table_pointer)})

    def encode_display(text: str) -> bytes:
        output = bytearray()
        for character in text:
            if ord(character) < 128:
                output.append(ord(character))
            elif character in native_symbols:
                output.extend(character.encode('cp932'))
            else:
                code = carrier_codes[character]
                output.extend((code >> 8, code & 255))
        return bytes(output)
    file_results = {}
    for game, filename in (('ORG', 'DATA_ORG.BIN'), ('PK', 'DATA_PK.BIN')):
        archive = CDAR(source_dir / filename)
        builder = CDARBuilder(archive)
        dictionary_entries = glossary_description_entry_indices(archive, game)
        modified_entries: dict[int, bytearray] = {}
        report = Counter()
        name_report = Counter()
        term_entry = 914 if game == 'ORG' else 1302
        game_key = 'main' if game == 'ORG' else 'fd'
        original_term_data = archive.data(term_entry)
        term_data = bytearray(original_term_data)
        glossary_label_ranges = dictionary_term_label_ranges(original_term_data)
        term_report = update_term_table(term_data, dictionary_terms[game_key], encode_display)
        if term_report['updated_records']:
            modified_entries[term_entry] = term_data
        ranges = ((0, 1024), (2048, 102336), (127616, 185092)) if game == 'ORG' else ((0, 1024), (2048, 126976), (159744, 226432))
        for start, end in ranges:
            for offset, source, raw in table_strings(original_term_data, start, end):
                if any((field_start < offset + len(raw) and offset < field_end for field_start, field_end in glossary_label_ranges)):
                    name_report['glossary_label_fields_preserved'] += 1
                    continue
                prefix = table_string_prefix(raw, source)
                if prefix is None:
                    name_report['skipped_prefix_or_format'] += 1
                    continue
                field_size = len(raw) + 1
                if is_kana_reading(source):
                    term_data[offset:offset + field_size] = prefix + b'\x00' * (field_size - len(prefix))
                    name_report['ruby_readings_cleared'] += 1
                    continue
                if source in NON_DISPLAY_TABLE_STRINGS:
                    name_report['non_display_format_skipped'] += 1
                    continue
                target, method = resolve_fixed_table_translation(source, resolver)
                if target is None:
                    name_report['unmatched'] += 1
                    continue
                capacity = len(raw) - len(prefix)
                encoded = encode_display(target)
                if len(encoded) > capacity:
                    compacted = shorten_static_translation(target, capacity, encode_display)
                    if compacted is None:
                        name_report['too_long'] += 1
                        continue
                    target = compacted
                    encoded = encode_display(target)
                    name_report['capacity_compacted'] += 1
                    name_report['manual_capacity_compacted'] += int(method.startswith('manual'))
                term_data[offset:offset + field_size] = prefix + encoded + b'\x00' + b'\x00' * (field_size - len(prefix) - len(encoded) - 1)
                name_report['translated'] += 1
                name_report['preserved_prefix_records'] += int(bool(prefix))
                name_report[method] += 1
        if term_data != archive.data(term_entry):
            modified_entries[term_entry] = term_data
        for entry_index in range(archive.count):
            head = archive.peek(entry_index, 4)
            if head in (b'GT1G', b'KTSS', b'CDAR') or head[:2] == b'PK':
                continue
            try:
                data = archive.data(entry_index)
            except Exception:
                continue
            messages = visible_messages(data)
            if not messages:
                continue
            instructions = EXTRACTOR.walk_safe(data)
            instruction_indices = {instruction[0]: index for index, instruction in enumerate(instructions)}
            original_size = len(data)
            updated = bytearray(modified_entries.get(entry_index, data))
            text_payloads: dict[int, bytes] = {}
            text_insertions: dict[int, bytes] = {}
            for message in messages:
                translated, method = resolver.resolve(message['source'])
                if translated is None:
                    report['untranslated'] += 1
                    report[method] += 1
                    continue
                source_icons = native_button_symbols(message['source'])
                target_icons = native_button_symbols(translated)
                if source_icons != target_icons:
                    raise ValueError((game, entry_index, 'native button symbol sequence changed', message['source'], translated, source_icons, target_icons))
                parts, segments = split_target_by_macros(message, translated)
                if parts is None:
                    report['macro_alignment_skipped'] += 1
                    continue
                max_width = message_max_width(message, instructions, instruction_indices, entry_index, dictionary_entries, source_layout_widths)
                translated, replacement_bytes, message_anchor_count, compactions, overrun = allocate_message_translation(message, translated, encode_display, resolver, dictionary_terms[game_key], max_width, allow_compaction=not allow_overflow, preserve_slot_capacity=not allow_overflow)
                translated_parts, translated_segments = split_target_by_macros(message, translated)
                if translated_parts is None or any((part and (not slots) for part, slots in zip(translated_parts, translated_segments))):
                    report['translation_text_without_native_slot'] += 1
                    if not allow_overflow:
                        report['macro_alignment_skipped'] += 1
                        continue
                    raise ValueError((game, entry_index, 'translation text has no native text record', message['source'], translated))
                if overrun and (not allow_overflow):
                    report['too_long_or_no_slot'] += 1
                    report['control_flow_capacity_skipped'] += 1
                    continue
                report['accepted_overflow_messages'] += int(bool(overrun))
                report['accepted_overflow_bytes'] += overrun
                report['capacity_compactions'] += compactions
                report['semantic_style_anchors'] += message_anchor_count
                for slot, payload in replacement_bytes:
                    if slot is not None:
                        text_payloads[slot['offset']] = payload
                report['translated'] += 1
                report[method] += 1
                report['padding_bytes'] += sum((len(payload) - len(payload.rstrip(b' ')) for slot, payload in replacement_bytes if slot is not None))
                report['expanded_text_bytes'] += sum((max(0, len(payload) - len(slot['body'])) for slot, payload in replacement_bytes if slot is not None))
                report['expanded_text_records'] += sum((1 for slot, payload in replacement_bytes if slot is not None and len(payload) > len(slot['body'])))
                report['inserted_text_bytes'] += sum((len(payload) for slot, payload in replacement_bytes if slot is None))
                log.append({'game': game, 'entry': entry_index, 'source': message['source'], 'translation': translated, 'method': method, 'original_bytes': sum((len(slot['body']) for slot in message['tokens'] if slot['kind'] == 'text')), 'translation_bytes': sum((len(payload.rstrip(b' ')) for slot, payload in replacement_bytes if slot is not None)), 'expanded_bytes': sum((max(0, len(payload) - len(slot['body'])) for slot, payload in replacement_bytes if slot is not None)), 'inserted_bytes': sum((len(payload) for slot, payload in replacement_bytes if slot is None))})
            if text_payloads or text_insertions:
                updated = bytearray(rewrite_text_records(bytes(updated), text_payloads, text_insertions))
                if len(updated) != original_size and (not allow_overflow):
                    raise AssertionError((filename, entry_index, 'script byte length changed', original_size, len(updated)))
                report['script_expansion_bytes'] += len(updated) - original_size
                report['inserted_text_records'] += len(text_insertions)
            if updated != data:
                modified_entries[entry_index] = updated
        for index, data in modified_entries.items():
            builder.replace(index, bytes(data))
        output = output_dir / filename
        file_results[filename] = {'romfs_source_bytes': source_dir.joinpath(filename).stat().st_size, 'changed_entries': len(modified_entries), 'sha256': None, 'name_table': dict(name_report), 'dictionary_terms': term_report, 'story': dict(report)}
        file_results[filename]['archive'] = builder.write(output)
        file_results[filename]['sha256'] = file_results[filename]['archive']['sha256']
        archive.close()
        print('PATCHED', filename, file_results[filename], flush=True)
    mapping_path = output_dir / 'carrier_map.json'
    mapping_path.write_text(json.dumps({character: f'{code:04X}' for character, code in carrier_codes.items()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    ledger_path = output_dir / 'translation_ledger.jsonl'
    with ledger_path.open('w', encoding='utf-8', newline='\n') as ledger:
        for row in log:
            if 'source' in row:
                ledger.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    common_archive = CDAR(source_dir / 'DATA_CMN.BIN')
    common_builder = CDARBuilder(common_archive)
    font_report = {}
    atlas = FontAtlas(work, carrier_codes, target_texts, static_codes)
    for index, label in ((128, 'fill'), (563, 'outline')):
        original = common_archive.data(index)
        patched = atlas._patch_bank(original, outlined=label == 'outline')
        common_builder.replace(index, patched)
        font_report[str(index)] = {'role': label, 'original_bytes': len(original), 'patched_bytes': len(patched), 'sha256': hashlib.sha256(patched).hexdigest()}
    embedded_script_archives = patch_embedded_script_archives(work, source_dir, output_dir, common_archive, common_builder)
    common_path = output_dir / 'DATA_CMN.BIN'
    runtime_font_pack = patch_nested_font_archive(work, common_archive, common_builder, atlas)
    common_result = common_builder.write(common_path)
    common_archive.close()
    return {'translation_plan': dict(plan_stats), 'dictionary_translation': dictionary_stats, 'files': file_results, 'common_archive': common_result, 'embedded_script_archives': embedded_script_archives, 'font': {'font_name': '霞鹜文楷 (LXGW WenKai Regular)', 'font_path': str(atlas.font_path), 'carrier_character_count': len(carrier_codes), 'native_original_symbols_preserved': len(native_symbols), 'source_codepoint_count': len(source_char_codes), 'available_unused_slots': len(available_codes), 'native_font_table_entries': len(static_codes), 'carrier_index_range': [min(carrier_indices.values()), max(carrier_indices.values())], 'native_cell_layout': 'CP932 lookup rank; one 60x60 glyph per slot; 34x4=136 slots/page', 'render_size_px': {'fill': FONT_FILLED_SIZE, 'outline': FONT_OUTLINED_SIZE}, 'outlined_vertical_scale': FONT_OUTLINED_SCALE_Y, 'native_han_median_alpha_bbox_px': {'fill': [56, 54], 'outline': [44, 42]}, 'font_software': 'Pillow FreeType renderer', 'atlas_textures': font_report, 'runtime_font_pack': runtime_font_pack, 'runtime_tested': False}, 'text_layout': {'surface_max_width_cells': source_layout_widths, 'surface_message_counts': dict(source_layout_surface_counts), 'surface_width_basis': 'native 1.0.1 display-line measurements recorded in the Haruka 6 DX feedback audit; per-surface categories prevent applying dialogue width to dictionary/help/map/settings text', 'dictionary_label_max_width_cells': DICTIONARY_LABEL_MAX_WIDTH}}

def main() -> int:
    parser = argparse.ArgumentParser(description='Build an Atmosphere patch candidate for Haruka 6 DX.')
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_b29c53e256'))
    parser.add_argument('--source', type=Path, default=ROOT / _ptp_config.value('input_b29c53e256') / 'resources')
    parser.add_argument('--database', type=Path, default=ROOT / _ptp_config.value('input_b29c53e256') / 'translations.sqlite')
    parser.add_argument('--output', type=Path, default=ROOT / _ptp_config.value('input_b29c53e256') / 'candidate' / 'romfs')
    parser.add_argument('--report', type=Path, default=ROOT / _ptp_config.value('input_b29c53e256') / 'patch_report.json')
    parser.add_argument('--allow-overflow', action='store_true', help='disabled: script text-record expansion is not verified safe')
    args = parser.parse_args()
    if args.allow_overflow:
        parser.error('script text-record expansion is disabled until all byte-offset references are proven safe')
    args.output.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    report = build_translation_assets(args.work, args.database, args.source, args.output, log, allow_overflow=args.allow_overflow)
    report.update({'title_id': TITLE_ID, 'effective_game_version': '1.0.1', 'patch_type': 'Atmosphere LayeredFS candidate', 'overflow_policy': 'expand_existing_text_records' if args.allow_overflow else 'skip_over_capacity_messages', 'runtime_tested': False, 'original': json.loads((args.work / 'source_verification.json').read_text(encoding='utf-8')), 'translation_records': sum((1 for _ in log if 'source' in _))})
    source_messages = sum((len((args.work / f'{filename}.extracted.txt').read_text(encoding='utf-8-sig').splitlines()) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    capacity_skips = sum((report['files'][filename]['story'].get('too_long_or_no_slot', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    macro_skips = report['translation_plan'].get('macro_alignment_skips', 0)
    name_capacity_skips = sum((report['files'][filename]['name_table'].get('too_long', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    name_unmatched = sum((report['files'][filename]['name_table'].get('unmatched', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    name_prefix_skips = sum((report['files'][filename]['name_table'].get('skipped_prefix_or_format', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    unplaced_text_skips = sum((report['files'][filename]['story'].get('translation_text_without_native_slot', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    translated_messages = report['translation_records']
    report['script_coverage'] = {'source_messages': source_messages, 'translated_messages': translated_messages, 'untranslated_messages': source_messages - translated_messages, 'capacity_skips': capacity_skips, 'macro_alignment_skips': macro_skips, 'name_capacity_skips': name_capacity_skips, 'name_unmatched': name_unmatched, 'name_prefix_skips': name_prefix_skips, 'translation_text_without_native_slot': unplaced_text_skips, 'complete': source_messages == translated_messages and (not capacity_skips) and (not macro_skips) and (not name_capacity_skips) and (not name_unmatched) and (not name_prefix_skips) and (not unplaced_text_skips)}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('REPORT', args.report, flush=True)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
