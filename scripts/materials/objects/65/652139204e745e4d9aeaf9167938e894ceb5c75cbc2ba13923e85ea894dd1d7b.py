"""Build a native Atmosphere translation patch for SWEET CLOWN."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from datetime import datetime
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import zipfile
from PIL import Image, ImageFont
from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_e708759494')
ROMFS = WORK / 'merged_romfs' / '1'
MAIN = WORK / 'merged_romfs' / '0' / 'main'
MAIN_FLAT = WORK / 'main.flat'
EXTRACTOR = ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'
sys.path.insert(0, str(EXTRACTOR))
from _lib import gss_lsdarc as archive
from _lib.gss_scr3 import SIZES, disasm
import sweetclown_extract as extractor
from shini_font_layout import baseline_glyph, typography
TITLE_ID = '010028D0148E6000'
UPDATE_VERSION = 131072
PATCH_VERSION = '0.1.0'
FONT_PATH = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
FONT_LICENSE = ROOT / '_shared' / 'fonts' / 'OFL.txt'
DB_PATH = Path(_ptp_config.value('input_0aee06ac77'))
INPUT_PATH = Path(_ptp_config.value('input_104eaaa207'))
OUTPUT_PATH = Path(_ptp_config.value('input_57dbc09c13'))
REPORT_PATH = ROOT / '解析报告' / '[NS-JP]SWEET CLOWN_汉化补丁验收.md'
TITLE_NAME = 'SWEET CLOWN ～午前三時のオカシな道化師～'
PACKAGE_NAME = f'[NS-JP]SWEET CLOWN_简体中文补丁_v{PATCH_VERSION}.zip'
MANUAL_SCRIPT = _ptp_config.value('manual_script_c8a2e8f181')
NAME_TRANSLATIONS = _ptp_config.value('name_translations_2a3edc12f2')
CSV_EXTRA_TRANSLATIONS = _ptp_config.value('csv_extra_translations_2fa371d7ff')
NATIVE_TRANSLATIONS = _ptp_config.value('native_translations_ae70ae959e')
FONT_WIDTH = 6720
FONT_HEIGHT = 3840
CELL = 60
FONT_HEADER_BYTES = 1042
SLOT_SIGNATURE = struct.pack('<HHH', 33088, 33150, 256)
RE_CONTROL = re.compile('\\\\[a-zA-Z]')
RE_FORMAT = re.compile('%(?:%|\\d*\\$?[dsf])')

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def normalize(text: str) -> str:
    return re.sub('\\s+', '', text)

def pack_archive(entries, blobs):
    index = bytearray(b'LSDARC V.100' + struct.pack('<I', len(entries)))
    payload = bytearray()
    for entry in entries:
        blob = blobs[entry['name']]
        padded_size = len(blob) + 2047 & ~2047
        index.extend(struct.pack('<IIII', 0, len(payload), len(blob), padded_size))
        index.extend(entry['name'].encode('cp932') + b'\x00')
        payload.extend(blob)
        payload.extend(b'\x00' * (padded_size - len(blob)))
    return (bytes(index), bytes(payload))

def load_archive_bytes(index_blob: bytes, archive_blob: bytes):
    assert index_blob[:12] == archive.MAGIC
    count, = struct.unpack_from('<I', index_blob, 12)
    cursor = 16
    entries = []
    for index in range(count):
        assert cursor + 16 <= len(index_blob)
        packed, offset, unpacked_size, stored_size = struct.unpack_from('<IIII', index_blob, cursor)
        cursor += 16
        stop = index_blob.find(b'\x00', cursor)
        assert stop >= cursor
        name = index_blob[cursor:stop].decode('cp932')
        cursor = stop + 1
        assert offset + stored_size <= len(archive_blob)
        entries.append({'idx': index, 'isp': bool(packed), 'off': offset, 'usz': unpacked_size, 'sz': stored_size, 'name': name})
    assert cursor == len(index_blob)
    return (entries, archive_blob)

def font_mapping(native: bytes):
    starts = [match.start() for match in re.finditer(re.escape(SLOT_SIGNATURE), native)]
    assert len(starts) == 1, [hex(offset) for offset in starts]
    range_start = starts[0]
    ranges = [struct.unpack_from('<HHH', native, range_start + 6 * index) for index in range(23)]
    assert ranges[0] == (33088, 33150, 256)
    assert ranges[19] == (34975, 35068, 811)
    extended = []
    cursor = range_start + 24 * 6
    while cursor + 2 <= len(native):
        code, = struct.unpack_from('<H', native, cursor)
        if not code:
            break
        extended.append(code)
        cursor += 2
    assert len(extended) == 3390 and extended[0] == 39071 and (len(set(extended)) == len(extended))
    later = {code: 3776 + position for position, code in enumerate(extended)}

    def index(code: int):
        if code < 256:
            if code < 128:
                return max(0, code - 32)
            if code <= 223:
                return code - 64
            return None
        if code >= 39028:
            return later.get(code)
        if code >> 8 > 136:
            adjusted = code - (1 if code & 128 else 0)
            return (16742144 + adjusted >> 8) * 188 + (adjusted & 255) + 841 & 65535
        for first, last, slot in ranges[:20]:
            if first <= code <= last:
                return code - first + slot
        return None
    return index

def glyph_box(index: int):
    x = ((index & 15) + (index >> 10) * 16) * CELL
    y = (index >> 4 & 63) * CELL
    assert x + CELL <= FONT_WIDTH and y + CELL <= FONT_HEIGHT, (hex(index), x, y)
    return (x, y, x + CELL, y + CELL)

def font_alpha_index_map(blob: bytes):
    palette = [blob[18 + index * 4:22 + index * 4] for index in range(256)]
    white_indices = [index for index, color in enumerate(palette) if color[:3] == b'\xff\xff\xff']
    assert white_indices and min((palette[index][3] for index in white_indices)) == 0
    assert max((palette[index][3] for index in white_indices)) == 255
    return bytes((min(white_indices, key=lambda index: abs(palette[index][3] - alpha)) for alpha in range(256)))

def decode_font_atlas(blob: bytes):
    assert len(blob) == FONT_HEADER_BYTES + FONT_WIDTH * FONT_HEIGHT
    assert blob[:3] == b'\x00\x01\x01'
    assert struct.unpack_from('<HHBB', blob, 12) == (FONT_WIDTH, FONT_HEIGHT, 8, 0)
    alpha_table = bytes(blob[21:FONT_HEADER_BYTES:4])
    assert len(alpha_table) == 256
    pixels = blob[FONT_HEADER_BYTES:].translate(alpha_table)
    return Image.frombytes('L', (FONT_WIDTH, FONT_HEIGHT), pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def read_operands(blob: bytes, offset: int, size: int):
    operands = []
    cursor = offset + 6
    end = offset + size
    while cursor < end:
        kind = blob[cursor]
        cursor += 1
        if kind == 3:
            stop = blob.index(0, cursor, end)
            operands.append((kind, blob[cursor:stop]))
            cursor = stop + 1
        else:
            length = SIZES[kind]
            operands.append((kind, blob[cursor:cursor + length]))
            cursor += length
    assert cursor == end
    return operands

def load_translations():
    matches = [path for path in DB_PATH.glob('*SWEET CLOWN*.zip') if path.is_file()]
    assert len(matches) == 1, [str(path) for path in matches]
    database_path = matches[0]
    with zipfile.ZipFile(database_path) as source_zip:
        member = next((name for name in source_zip.namelist() if name.endswith('.sqlite')))
        connection = sqlite3.connect(':memory:')
        connection.deserialize(source_zip.read(member))
    exact = defaultdict(set)
    normalized = defaultdict(set)
    for source, machine, origin in connection.execute('SELECT source, machineTrans, origin FROM artificialtrans'):
        target = json.loads(machine or '{}').get('rengong')
        if isinstance(target, str) and target.strip():
            target = target.replace('\u200b', '')
            for key in {source, origin} - {None, ''}:
                exact[key].add(target)
                normalized[normalize(key)].add(target)
    connection.close()
    return (database_path, exact, normalized)

def find_translation(source: str, exact, normalized):
    candidates = exact.get(source, set())
    source_kind = 'SQLite artificialtrans.rengong exact'
    if not candidates:
        candidates = normalized.get(normalize(source), set())
        source_kind = 'SQLite artificialtrans.rengong whitespace match'
    if len(candidates) == 1:
        return (next(iter(candidates)), source_kind)
    if len(candidates) > 1:
        raise ValueError(('ambiguous manual translation', source, sorted(candidates)[:5]))
    if source in MANUAL_SCRIPT:
        return (MANUAL_SCRIPT[source], 'contextual manual translation')
    raise KeyError(('untranslated visible text', source))

def expand_segment(raw: str, slot_ids, slot_cursor: int):
    slots = []

    def replace_slot(_match):
        nonlocal slot_cursor
        slot_id = slot_ids[slot_cursor] if slot_cursor < len(slot_ids) else ''
        slot_cursor += 1
        slots.append(slot_id)
        return extractor.NAME_SLOTS.get(slot_id, '')
    return (re.sub('%s', replace_slot, raw), slots, slot_cursor)

def restore_dynamic_names(raw: str, expanded: str, target: str, slot_ids):
    claims = []
    used = []
    slot_cursor = 0
    for token in re.finditer('%s|@GameLast', raw):
        if token.group() == '%s':
            slot_id = slot_ids[slot_cursor] if slot_cursor < len(slot_ids) else ''
            slot_cursor += 1
            default_name = extractor.NAME_SLOTS.get(slot_id, '')
            replacement = '%s'
            slot_label = slot_id
        else:
            default_name = '橿野'
            replacement = '@GameLast'
            slot_label = '@GameLast'
        if not default_name:
            continue
        prefix = raw[:token.start()]
        prefix_slots = slot_ids[:prefix.count('%s')]
        prefix_cursor = 0

        def replace_prefix(_match):
            nonlocal prefix_cursor
            slot_id = prefix_slots[prefix_cursor] if prefix_cursor < len(prefix_slots) else ''
            prefix_cursor += 1
            return extractor.NAME_SLOTS.get(slot_id, '')
        visible_prefix = re.sub('%s', replace_prefix, prefix).replace('@GameLast', '橿野')
        visible_prefix = RE_CONTROL.sub('', visible_prefix).strip()
        expected = len(target) * min(len(visible_prefix), len(expanded)) / max(1, len(expanded))
        candidates = []
        for match in re.finditer(re.escape(default_name), target):
            span = (match.start(), match.end())
            if any((start < span[1] and span[0] < end for start, end in used)):
                continue
            candidates.append((abs(match.start() - expected), match.start(), match.end()))
        if candidates:
            _, start, end = min(candidates)
            used.append((start, end))
            claims.append((start, end, replacement, slot_label))
    result = target
    for start, end, replacement, slot in sorted(claims, reverse=True):
        result = result[:start] + replacement + result[end:]
    return (result, claims)

def translate_segments(raw: str, opcode: int, operands, exact, normalized, context, events):
    slot_ids = [value.hex() for kind, value in operands[1:] if kind == 6] if opcode == 252 else []
    slot_cursor = 0
    output = []
    for segment_index, raw_segment in enumerate(raw.split('\\c')):
        if opcode == 252:
            expanded, segment_slots, slot_cursor = expand_segment(raw_segment, slot_ids, slot_cursor)
        else:
            expanded, segment_slots = (raw_segment, [])
        source = extractor.clean(expanded)
        if not source:
            output.append(raw_segment)
            continue
        target, source_kind = find_translation(source, exact, normalized)
        target, claims = restore_dynamic_names(raw_segment, expanded, target, segment_slots)
        assert not re.search('[\\x00\\r]', target), (context, target)
        events.append({'kind': 'scenario_text', 'source': source, 'target': target, 'translation_source': source_kind, 'location': {**context, 'segment': segment_index}, 'dynamic_name_claims': [{'token': token, 'slot': slot} for _, _, token, slot in claims]})
        output.append(target)
    return '\\c'.join(output)

def plan_scripts(entries, scripts, ordered_names, exact, normalized):
    changes = {}
    events = []
    nameplate_events = []
    counts = Counter()
    visible_scripts = set(ordered_names) | {'PRG_ROUTE'}
    for entry in entries:
        name = entry['name']
        rows, error = disasm(scripts[name])
        assert error is None
        for offset, opcode, size, ident, operands in rows:
            raw_operands = read_operands(scripts[name], offset, size)
            slot_values = {value.hex() for kind, value in raw_operands if kind == 6}
            if opcode == 253 and '3403' in slot_values:
                for operand_index, (kind, value) in enumerate(raw_operands):
                    if kind != 3:
                        continue
                    old_name = value.decode('cp932')
                    leading = len(old_name) - len(old_name.lstrip(' \u3000'))
                    trailing = len(old_name) - len(old_name.rstrip(' \u3000'))
                    end = len(old_name) - trailing if trailing else len(old_name)
                    core = old_name[leading:end]
                    if not core:
                        continue
                    target = NAME_TRANSLATIONS.get(core)
                    if target is None:
                        counts['unknown_nameplate_fields'] += 1
                        continue
                    translated = old_name[:leading] + target + (old_name[len(old_name) - trailing:] if trailing else '')
                    if translated != old_name:
                        changes[name, offset, operand_index] = translated
                    nameplate_events.append({'kind': 'nameplate', 'source': old_name, 'target': translated, 'translation_source': '人工译库姓名用法一致性', 'location': {'script': name, 'offset': offset, 'id': ident, 'operand': operand_index}})
                    counts['nameplate_fields'] += 1
            if name not in visible_scripts:
                continue
            if opcode in (90, 252, 240):
                operand_index = next((index for index, (kind, _) in enumerate(raw_operands) if kind == 3), None)
                if operand_index is None:
                    continue
                value = raw_operands[operand_index][1].decode('cp932')
                target = translate_segments(value, opcode, raw_operands, exact, normalized, {'script': name, 'offset': offset, 'id': ident, 'opcode': opcode, 'operand': operand_index}, events)
                changes[name, offset, operand_index] = target
                counts[{90: 'message_operands', 252: 'format_operands', 240: 'title_operands'}[opcode]] += 1
                if name == 'PRG_ROUTE' and opcode == 240:
                    counts['route_title_operands'] += 1
            elif opcode == 92:
                for operand_index, (kind, value) in enumerate(raw_operands):
                    if kind != 3:
                        continue
                    original = value.decode('cp932')
                    body, separator, suffix = original.rpartition(',')
                    assert separator, (name, ident, original)
                    source = extractor.clean(body)
                    target, source_kind = find_translation(source, exact, normalized)
                    assert not re.search('[\\x00\\r\\n,]', target), (name, ident, target)
                    changes[name, offset, operand_index] = target + separator + suffix
                    events.append({'kind': 'choice', 'source': source, 'target': target, 'translation_source': source_kind, 'location': {'script': name, 'offset': offset, 'id': ident, 'opcode': opcode, 'operand': operand_index}})
                    counts['choice_operands'] += 1
    assert counts['unknown_nameplate_fields'] == 0
    return (changes, events, nameplate_events, counts)

def encode_script_text(text: str, char_encoding):
    output = bytearray()
    for character in text:
        if character in char_encoding:
            output.extend(char_encoding[character])
        elif character.isascii():
            output.extend(character.encode('cp932'))
        else:
            raise KeyError(('missing glyph encoding', character, ord(character)))
    assert b'\x00' not in output
    return bytes(output)

def build_scripts(entries, original_scripts, changes, char_encoding):
    new_scripts = {}
    counts = Counter()
    for entry in entries:
        name = entry['name']
        original = original_scripts[name]
        rows, error = disasm(original)
        assert error is None and rows
        rebuilt = bytearray(original[:16])
        for offset, opcode, size, ident, _ in rows:
            original_operands = read_operands(original, offset, size)
            instruction_start = len(rebuilt)
            rebuilt.extend(b'\x00' * 6)
            for operand_index, (kind, value) in enumerate(original_operands):
                target = changes.get((name, offset, operand_index))
                if target is not None:
                    assert kind == 3
                    value = encode_script_text(target, char_encoding)
                    counts['modified_operands'] += 1
                rebuilt.append(kind)
                rebuilt.extend(value)
                if kind == 3:
                    rebuilt.append(0)
            command_size = len(rebuilt) - instruction_start
            assert command_size <= 65535, (name, ident, command_size)
            struct.pack_into('<HHH', rebuilt, instruction_start, opcode, command_size, ident)
        rebuilt.extend(original[rows[-1][0] + rows[-1][2]:])
        patched = bytes(rebuilt)
        checked, checked_error = disasm(patched)
        assert checked_error is None and len(checked) == len(rows), (name, checked_error)
        assert patched[:16] == original[:16]
        new_scripts[name] = patched
        counts['scripts_changed'] += patched != original
        counts['instructions'] += len(rows)
    return (new_scripts, counts)

def rewrite_sjistext(source: bytes, replacement_map):
    text = source.decode('utf-8-sig')
    rows = list(csv.reader(io.StringIO(text, newline='')))
    changed = []
    for row_index, row in enumerate(rows):
        if row and row[0] in replacement_map and (replacement_map[row[0]] != row[0]):
            changed.append({'row': row_index + 1, 'source': row[0], 'target': replacement_map[row[0]], 'translation_source': '原生字符串补译/主程序文字表'})
            row[0] = replacement_map[row[0]]
    output = io.StringIO(newline='')
    csv.writer(output, lineterminator='\r\n', quoting=csv.QUOTE_MINIMAL).writerows(rows)
    rebuilt = output.getvalue().encode('utf-8')
    readback = list(csv.reader(io.StringIO(rebuilt.decode('utf-8'), newline='')))
    assert len(readback) == len(rows)
    assert all((len(before) == len(after) for before, after in zip(rows, readback, strict=True)))
    return (rebuilt, changed)

def update_unicode_table(original: bytes, char_encoding):
    fields = original.split(b'\x00')
    assert fields[-1] == b'' and len(fields) % 2 == 1
    pairs = [(fields[index].decode('utf-8'), fields[index + 1]) for index in range(0, len(fields) - 1, 2)]
    positions = defaultdict(list)
    for index, (character, _) in enumerate(pairs):
        positions[character].append(index)
    added = 0
    replaced = 0
    for character, code in sorted(char_encoding.items()):
        if character.isascii():
            continue
        current = positions.get(character, [])
        if current:
            for index in current:
                if pairs[index][1] != code:
                    pairs[index] = (character, code)
                    replaced += 1
        else:
            positions[character] = [len(pairs)]
            pairs.append((character, code))
            added += 1
    result = b''.join((character.encode('utf-8') + b'\x00' + code + b'\x00' for character, code in pairs))
    return (result, {'added': added, 'replaced': replaced, 'records': len(pairs)})

def font_aliases(native, original_scripts, original_fonts, translated_chars, retained_chars, font_path):
    index = font_mapping(native)
    unicode_fields = original_fonts['UNICODE_SJIS'].split(b'\x00')
    assert unicode_fields[-1] == b'' and len(unicode_fields) % 2 == 1
    unicode_map = defaultdict(set)
    for position in range(0, len(unicode_fields) - 1, 2):
        character = unicode_fields[position].decode('utf-8')
        code = unicode_fields[position + 1]
        if len(character) == 1:
            unicode_map[character].add(code)
    original_characters = set(retained_chars)
    for blob in original_scripts.values():
        rows, error = disasm(blob)
        assert error is None
        for _, _, _, _, operands in rows:
            for kind, value in operands:
                if kind == 3:
                    original_characters.update(value)
    used_indices = set()
    for character in original_characters:
        try:
            raw = character.encode('cp932')
        except UnicodeError:
            raw = b''
        glyph = index(int.from_bytes(raw, 'big')) if raw else None
        if glyph is None:
            glyph = next((index(int.from_bytes(code, 'big')) for code in unicode_map.get(character, set()) if index(int.from_bytes(code, 'big')) is not None), None)
        if glyph is not None:
            glyph_box(glyph)
            used_indices.add(glyph)
    valid_codes = {}
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            glyph = index(lead << 8 | trail)
            if glyph is None:
                continue
            try:
                previous_character = code.decode('cp932')
            except UnicodeError:
                continue
            if len(previous_character) != 1:
                continue
            try:
                glyph_box(glyph)
            except AssertionError:
                continue
            valid_codes.setdefault(glyph, (code, previous_character))
    char_encoding = {}
    slot_characters = {}
    custom_characters = []
    for character in sorted(translated_chars):
        try:
            code = character.encode('cp932')
        except UnicodeError:
            code = b''
        if character.isascii():
            char_encoding[character] = code
            continue
        glyph = index(int.from_bytes(code, 'big')) if code else None
        if glyph is not None and (glyph not in slot_characters or slot_characters[glyph] == character):
            char_encoding[character] = code
            slot_characters[glyph] = character
        else:
            custom_characters.append(character)
    free_slots = [(glyph, code, old_character) for glyph, (code, old_character) in sorted(valid_codes.items(), reverse=True) if glyph not in used_indices and glyph not in slot_characters]
    assert len(custom_characters) <= len(free_slots), (len(custom_characters), len(free_slots))
    custom_map = []
    for character, (glyph, code, old_character) in zip(custom_characters, free_slots):
        char_encoding[character] = code
        slot_characters[glyph] = character
        custom_map.append({'character': character, 'code': code.hex(), 'glyph': glyph, 'previous_character': old_character})
    with TTFont(font_path) as source_font:
        cmap = source_font.getBestCmap()
    missing = sorted((char for char in translated_chars if ord(char) > 32 and ord(char) not in cmap))
    assert not missing, missing[:50]
    original_blob = original_fonts['FONTMARU']
    assert len(original_blob) == FONT_HEADER_BYTES + FONT_WIDTH * FONT_HEIGHT
    image = decode_font_atlas(original_blob)
    indexed_image = Image.frombytes('L', (FONT_WIDTH, FONT_HEIGHT), original_blob[FONT_HEADER_BYTES:])
    indexed_image = indexed_image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    alpha_to_index = font_alpha_index_map(original_blob)
    face = ImageFont.truetype(str(font_path), 55)
    for glyph, character in sorted(slot_characters.items()):
        if character.isspace():
            continue
        code = char_encoding[character]
        sample_width = 30 if len(code) == 1 else CELL
        tile = baseline_glyph(face, character, cell=CELL, sample_width=sample_width)
        box = glyph_box(glyph)
        image.paste(tile, box)
        indexed_tile = Image.frombytes('L', (CELL, CELL), tile.tobytes().translate(alpha_to_index))
        indexed_image.paste(indexed_tile, box)
    new_font = original_blob[:FONT_HEADER_BYTES] + indexed_image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    new_unicode, unicode_counts = update_unicode_table(original_fonts['UNICODE_SJIS'], char_encoding)
    return (char_encoding, new_font, new_unicode, custom_map, unicode_counts, {'source_characters': len(original_characters), 'reserved_glyph_slots': len(used_indices), 'translated_characters': len(translated_chars), 'rendered_glyphs': len(slot_characters), 'custom_alias_glyphs': len(custom_map), 'available_custom_slots': len(free_slots), 'font_sha256': sha256_file(font_path), 'layout': {**typography(str(font_path), 55), 'cell_px': CELL, 'atlas_px': [FONT_WIDTH, FONT_HEIGHT]}}, slot_characters)

def make_ips(writes):
    result = bytearray(b'PATCH')
    previous_end = 0
    for offset, payload in sorted(writes.items()):
        absolute = offset + 256
        assert absolute > previous_end and absolute + len(payload) < 16777216
        assert 0 < len(payload) <= 65535
        result.extend(absolute.to_bytes(3, 'big'))
        result.extend(len(payload).to_bytes(2, 'big'))
        result.extend(payload)
        previous_end = absolute + len(payload)
    result.extend(b'EOF')
    return bytes(result)

def parse_ips(patch):
    assert patch.startswith(b'PATCH') and patch.endswith(b'EOF')
    writes = {}
    cursor = 5
    stop = len(patch) - 3
    while cursor < stop:
        address = int.from_bytes(patch[cursor:cursor + 3], 'big')
        length = int.from_bytes(patch[cursor + 3:cursor + 5], 'big')
        cursor += 5
        assert length and cursor + length <= stop
        writes[address] = patch[cursor:cursor + length]
        cursor += length
    assert cursor == stop
    return writes

def apply_ips(native, patch):
    result = bytearray(native)
    for address, payload in parse_ips(patch).items():
        offset = address - 256
        assert 0 <= offset and offset + len(payload) <= len(result)
        result[offset:offset + len(payload)] = payload
    return bytes(result)

def verify_scripts(entries, originals, patched, changes, char_encoding):
    reverse = defaultdict(set)
    for character, code in char_encoding.items():
        reverse[code].add(character)

    def decode_text(raw):
        output = []
        cursor = 0
        while cursor < len(raw):
            first = raw[cursor]
            length = 2 if 129 <= first <= 159 or 224 <= first <= 252 else 1
            code = raw[cursor:cursor + length]
            aliases = reverse.get(code)
            if aliases:
                assert len(aliases) == 1, (code, aliases)
                output.append(next(iter(aliases)))
            else:
                output.append(code.decode('cp932'))
            cursor += length
        return ''.join(output)
    stats = Counter()
    for entry in entries:
        name = entry['name']
        original = originals[name]
        new = patched[name]
        old_rows, old_error = disasm(original)
        new_rows, new_error = disasm(new)
        assert old_error is None and new_error is None and (len(old_rows) == len(new_rows))
        assert original[:16] == new[:16]
        for old_row, new_row in zip(old_rows, new_rows, strict=True):
            old_offset, opcode, size, ident, _ = old_row
            new_offset, new_opcode, new_size, new_ident, _ = new_row
            assert (opcode, ident) == (new_opcode, new_ident)
            old_operands = read_operands(original, old_offset, size)
            new_operands = read_operands(new, new_offset, new_size)
            assert len(old_operands) == len(new_operands)
            for operand_index, (old_operand, new_operand) in enumerate(zip(old_operands, new_operands, strict=True)):
                key = (name, old_offset, operand_index)
                if key not in changes:
                    assert old_operand == new_operand, (name, ident, operand_index)
                else:
                    assert old_operand[0] == new_operand[0] == 3
                    actual = decode_text(new_operand[1])
                    assert actual == changes[key], (name, ident, operand_index, actual, changes[key])
                    stats['string_operands_readback'] += 1
            stats['instructions_readback'] += 1
        assert new[new_rows[-1][0] + new_rows[-1][2]:] == original[old_rows[-1][0] + old_rows[-1][2]:]
    return dict(stats)

def verify_font(original_fonts, new_fonts, char_encoding, custom_map, rendered_cells, native):
    assert list(original_fonts) == list(new_fonts)
    assert all((original_fonts[name] == new_fonts[name] for name in ('RUBYFILE', 'SOFKEY')))
    source = original_fonts['FONTMARU']
    output = new_fonts['FONTMARU']
    assert len(source) == len(output) == FONT_HEADER_BYTES + FONT_WIDTH * FONT_HEIGHT
    assert source[:FONT_HEADER_BYTES] == output[:FONT_HEADER_BYTES]
    table_fields = new_fonts['UNICODE_SJIS'].split(b'\x00')
    assert table_fields[-1] == b'' and len(table_fields) % 2 == 1
    unicode_map = defaultdict(set)
    for position in range(0, len(table_fields) - 1, 2):
        unicode_map[table_fields[position].decode('utf-8')].add(table_fields[position + 1])
    glyph_index = font_mapping(native)
    image = decode_font_atlas(output)
    original_image = decode_font_atlas(source)
    for glyph, character in rendered_cells.items():
        if not character.isspace():
            assert image.crop(glyph_box(glyph)).getextrema()[1] > 0
    for item in custom_map:
        character = item['character']
        code = bytes.fromhex(item['code'])
        glyph = item['glyph']
        assert glyph_index(int.from_bytes(code, 'big')) == glyph
        assert code in unicode_map[character], (character, code.hex(), [item.hex() for item in sorted(unicode_map[character])])
        assert image.crop(glyph_box(glyph)).tobytes() != original_image.crop(glyph_box(glyph)).tobytes()
    for character, code in char_encoding.items():
        if not character.isascii():
            assert code in unicode_map[character], (character, code.hex(), [item.hex() for item in sorted(unicode_map[character])])

def file_candidates():
    title_dirs = [path for path in INPUT_PATH.iterdir() if path.is_dir() and 'SWEET CLOWN' in path.name]
    assert len(title_dirs) == 1, [str(path) for path in title_dirs]
    files = [path for path in title_dirs[0].iterdir() if path.is_file() and path.suffix.lower() == '.nsp']
    bases = [path for path in files if '010028D0148E6000' in path.name and '[v0]' in path.name]
    updates = [path for path in files if '010028D0148E6800' in path.name and '[v131072]' in path.name]
    assert len(bases) == 1 and len(updates) == 1, (bases, updates)
    return (bases[0], updates[0])

def build():
    assert ROMFS.exists() and MAIN.is_file() and MAIN_FLAT.is_file()
    assert FONT_PATH.is_file() and FONT_LICENSE.is_file()
    database_path, exact, normalized = load_translations()
    base_nsp, update_nsp = file_candidates()
    update_meta = WORK / 'update_pfs' / '2c3d97afe2b6343605fa23939ad1b532.cnmt.xml'
    assert update_meta.is_file()
    metadata = update_meta.read_text('utf-8')
    assert '<Version>131072</Version>' in metadata
    assert '0x010028d0148e6800' in metadata and '0x010028d0148e6000' in metadata
    script_entries, script_source_archive = archive.load(ROMFS / 'SCRDATA.BIN', ROMFS / 'SCRDATA.ARC')
    original_scripts = {entry['name']: archive.unpack_entry(script_source_archive, entry) for entry in script_entries}
    assert len(script_entries) == 386 and (not any((entry['isp'] for entry in script_entries)))
    ordered_names, reached_names, _ = extractor.build_order(original_scripts)
    assert len(ordered_names) == 368 and len(reached_names) == 379
    extracted_rows = []
    extraction_stats = {}
    for name in ordered_names:
        extracted_rows.extend(extractor.lines_of(name, original_scripts, extraction_stats))
    filtered_rows = list(extracted_rows)
    if any((text == extractor.SKIP_PROMPT for _, text in filtered_rows)):
        skip_index = next((index for index, (_, text) in enumerate(filtered_rows) if text == extractor.SKIP_PROMPT))
        del filtered_rows[skip_index:skip_index + 3]
    deduplicated_rows = []
    for row in filtered_rows:
        if deduplicated_rows and deduplicated_rows[-1][1] == row[1] and ((deduplicated_rows[-1][0], row[0]) == (90, 252)):
            continue
        deduplicated_rows.append(row)
    assert len(deduplicated_rows) == 44528, (len(deduplicated_rows), len(extracted_rows))
    font_entries, font_source_archive = archive.load(ROMFS / 'FONTDATA.BIN', ROMFS / 'FONTDATA.ARC')
    original_fonts = {entry['name']: archive.unpack_entry(font_source_archive, entry) for entry in font_entries}
    assert set(original_fonts) == {'FONTMARU', 'RUBYFILE', 'SOFKEY', 'UNICODE_SJIS'}
    assert all((entry['isp'] for entry in font_entries))
    main_nso = MAIN.read_bytes()
    assert main_nso[:4] == b'NSO0'
    build_id = main_nso[64:96].hex().upper()
    native = MAIN_FLAT.read_bytes()
    native_text_targets = {}
    native_events = []
    for offset, target in NATIVE_TRANSLATIONS.items():
        assert 0 <= offset < len(native), hex(offset)
        end = native.find(b'\x00', offset)
        assert end > offset, hex(offset)
        source = native[offset:end].decode('utf-8')
        assert RE_FORMAT.findall(source) == RE_FORMAT.findall(target), (hex(offset), source, target)
        assert source.count('\n') == target.count('\n'), (hex(offset), source, target)
        assert 0 < len(target.encode('utf-8')) <= len(source.encode('utf-8')), (hex(offset), source, target)
        if source in native_text_targets:
            assert native_text_targets[source] == target
        native_text_targets[source] = target
        native_events.append({'kind': 'native_system_text', 'source': source, 'target': target, 'translation_source': '当前模型语境补译', 'offset': hex(offset)})
    assert len(NATIVE_TRANSLATIONS) >= 90
    source_csv = (ROMFS / 'sjistext.csv').read_bytes()
    csv_targets = {**native_text_targets, **CSV_EXTRA_TRANSLATIONS}
    patched_csv, csv_events = rewrite_sjistext(source_csv, csv_targets)
    script_changes, script_events, nameplate_events, planning_counts = plan_scripts(script_entries, original_scripts, ordered_names, exact, normalized)
    assert planning_counts['unknown_nameplate_fields'] == 0
    assert planning_counts['choice_operands'] == 474
    assert planning_counts['route_title_operands'] == 1
    translated_chars = set(''.join(script_changes.values()))
    translated_chars.update(''.join(native_text_targets.values()))
    translated_chars.update(''.join((event['target'] for event in csv_events)))
    retained_chars = set()
    for source_script in original_scripts.values():
        rows, error = disasm(source_script)
        assert error is None
        for _, _, _, _, operands in rows:
            for kind, value in operands:
                if kind == 3:
                    retained_chars.update(value)
    for row in csv.reader(io.StringIO(source_csv.decode('utf-8-sig'), newline='')):
        if row:
            retained_chars.update(row[0])
    for offset in NATIVE_TRANSLATIONS:
        end = native.find(b'\x00', offset)
        retained_chars.update(native[offset:end].decode('utf-8'))
    char_encoding, fontmaru, unicode_sjis, custom_map, unicode_counts, font_counts, rendered_cells = font_aliases(native, original_scripts, original_fonts, translated_chars, retained_chars, FONT_PATH)
    new_scripts, script_build_counts = build_scripts(script_entries, original_scripts, script_changes, char_encoding)
    script_index, script_archive = pack_archive(script_entries, new_scripts)
    new_fonts = dict(original_fonts)
    new_fonts['FONTMARU'] = fontmaru
    new_fonts['UNICODE_SJIS'] = unicode_sjis
    font_index, font_archive = pack_archive(font_entries, new_fonts)
    native_writes = {}
    patched_native = bytearray(native)
    for source, target in native_text_targets.items():
        source_bytes = source.encode('utf-8')
        target_bytes = target.encode('utf-8')
        cursor = 0
        locations = []
        while True:
            location = native.find(source_bytes, cursor)
            if location < 0:
                break
            end = location + len(source_bytes)
            if (location == 0 or native[location - 1] == 0) and end < len(native) and (native[end] == 0):
                locations.append(location)
            cursor = location + 1
        assert locations, source
        replacement = target_bytes + b'\x00' * (len(source_bytes) - len(target_bytes))
        for location in locations:
            native_writes[location] = replacement
            patched_native[location:location + len(replacement)] = replacement
    ips = make_ips(native_writes)
    assert apply_ips(native, ips) == bytes(patched_native)
    stage = WORK / 'stage'
    assert not stage.exists(), f'Refuse to overwrite {stage}'
    stage.mkdir()
    payloads = {f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.BIN': script_index, f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.ARC': script_archive, f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.BIN': font_index, f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.ARC': font_archive, f'atmosphere/contents/{TITLE_ID}/romfs/sjistext.csv': patched_csv, f'atmosphere/exefs_patches/SweetClown_zhCN/{build_id}.ips': ips}
    for relative, data in payloads.items():
        path = stage / Path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    staged_scripts_index, staged_scripts_archive = archive.load(stage / f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.BIN', stage / f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.ARC')
    assert [entry['name'] for entry in staged_scripts_index] == [entry['name'] for entry in script_entries]
    staged_scripts = {entry['name']: archive.unpack_entry(staged_scripts_archive, entry) for entry in staged_scripts_index}
    script_checks = verify_scripts(script_entries, original_scripts, staged_scripts, script_changes, char_encoding)
    staged_font_index, staged_font_archive = archive.load(stage / f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.BIN', stage / f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.ARC')
    staged_fonts = {entry['name']: archive.unpack_entry(staged_font_archive, entry) for entry in staged_font_index}
    verify_font(original_fonts, staged_fonts, char_encoding, custom_map, rendered_cells, native)
    assert patched_native == apply_ips(native, (stage / f'atmosphere/exefs_patches/SweetClown_zhCN/{build_id}.ips').read_bytes())
    script_unique_source = len(deduplicated_rows)
    story_counts = Counter((event['kind'] for event in script_events))
    provenance_events = script_events + nameplate_events + native_events + [{'kind': 'native_text_table', 'source': event['source'], 'target': event['target'], 'translation_source': '当前模型语境补译', 'location': {'sjistext.csv row': event['row']}} for event in csv_events]
    provenance = io.StringIO(newline='')
    writer = csv.writer(provenance, lineterminator='\r\n')
    writer.writerow(['record_id', 'source_member', 'source_selector', 'source_text', 'target_text', 'context', 'translation_source', 'control_audit', 'status'])
    for event in provenance_events:
        location = event.get('location', {})
        writer.writerow([':'.join((str(value) for value in location.values())), location.get('script', 'main.flat'), json.dumps(location, ensure_ascii=False), event['source'], event['target'], event['kind'], event['translation_source'], json.dumps(event.get('dynamic_name_claims', []), ensure_ascii=False), 'translated'])
    OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
    package_path = OUTPUT_PATH / PACKAGE_NAME
    assert not package_path.exists(), f'Refuse to overwrite {package_path}'
    now = datetime.now().astimezone().isoformat(timespec='seconds')
    database_path = next((path for path in DB_PATH.glob('*SWEET CLOWN*.zip') if path.is_file()))
    base_nsp, update_nsp = file_candidates()
    update_program = WORK / 'update_pfs' / '93628797837c109615c51fed05cdd55e.nca'
    payload_hashes = {name: {'size': len(data), 'sha256': sha256_bytes(data)} for name, data in payloads.items()}
    summary = {'game': TITLE_NAME, 'title_id': TITLE_ID, 'target_platform': 'Nintendo Switch / Atmosphère LayeredFS + ExeFS IPS', 'patch_version': PATCH_VERSION, 'base_version': 0, 'update_version': UPDATE_VERSION, 'build_id': build_id, 'created': now, 'runtime_tested': False, 'source': {'base_nsp': {'path': str(base_nsp), 'size': base_nsp.stat().st_size, 'sha256': sha256_file(base_nsp)}, 'update_nsp': {'path': str(update_nsp), 'size': update_nsp.stat().st_size, 'sha256': sha256_file(update_nsp)}, 'update_program_nca': {'path': str(update_program), 'size': update_program.stat().st_size, 'sha256': sha256_file(update_program)}, 'main_nso_sha256': sha256_bytes(MAIN.read_bytes())}, 'translation_database': {'path': str(database_path), 'sha256': sha256_file(database_path), 'table': 'artificialtrans.machineTrans.rengong'}, 'coverage': {'scenario_and_titles': {'source_unique': script_unique_source, 'translated': script_unique_source, 'reviewed': 0}, 'choice_operands': planning_counts['choice_operands'], 'route_titles': planning_counts['route_title_operands'], 'nameplate_fields': planning_counts['nameplate_fields'], 'default_names': {'source': ['橿野', '柘榴'], 'localized_form': ['橿野', '柘榴'], 'runtime_tested': False}, 'native_system_strings': {'unique_translated': len(native_text_targets), 'occurrences_patched': len(native_writes), 'sjistext_csv_rows': len(csv_events)}, 'dictionary_entries': 0}, 'counts': {'source_scripts': len(script_entries), 'reached_scripts': len(ordered_names), 'script_instructions_readback': script_checks['instructions_readback'], 'translated_operands_readback': script_checks['string_operands_readback'], 'scripts_changed': script_build_counts['scripts_changed'], 'nameplate_unique': len({event['source'].strip(' \u3000') for event in nameplate_events}), 'native_system_strings': len(native_text_targets), 'font': font_counts, 'unicode_table': unicode_counts, 'custom_aliases': len(custom_map)}, 'known_exclusions': ['Artwork, CG-embedded captions and movie subtitles are not modified.', 'The Japanese Switch system keyboard remains system-provided; the in-game name-entry prompt is translated.', 'The verified Switch script/resource inventory contains no glossary entries.', 'Developer/debug strings and test menus are not translated.'], 'open_issues': ['Screen fit and glyph appearance require visual confirmation; runtime testing is not permitted for this task.', "The update's soft-wrap layout is not visually reflowed; original click/page boundaries are preserved.", 'This patch is locked to update v131072 and its recorded Build ID.'], 'checks': {'source_version_verified': True, 'script_reparse_and_operand_readback': True, 'font_mapping_and_atlas_readback': True, 'native_ips_roundtrip': True, 'runtime_tested': False}, 'payloads': payload_hashes}
    checksum_text = ''.join((f"{item['sha256']}  {name}\n" for name, item in sorted(payload_hashes.items())))
    (stage / 'SHA256SUMS.txt').write_text(checksum_text, encoding='ascii')
    (stage / '翻译来源.csv').write_text(provenance.getvalue(), encoding='utf-8-sig', newline='')
    (stage / '构建摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / '字体编码扩展.json').write_text(json.dumps(custom_map, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / 'OFL.txt').write_bytes(FONT_LICENSE.read_bytes())
    readme = f"# {TITLE_NAME} 简体中文补丁 v{PATCH_VERSION}\n\n适用 Title ID：`{TITLE_ID}`；本体 NSP 版本 0，要求安装官方更新内部版本 `{UPDATE_VERSION}`，Build ID `{build_id}`。\n\n将 ZIP 内 `atmosphere/` 文件夹合并到 SD 卡根目录。卸载时删除 `atmosphere/contents/{TITLE_ID}{_ptp_config.value('text_data_4e6b173752')}"
    (stage / '安装说明.md').write_text(readme, encoding='utf-8')
    with zipfile.ZipFile(package_path, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as output_zip:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                output_zip.write(path, path.relative_to(stage).as_posix())
    with zipfile.ZipFile(package_path) as output_zip:
        assert output_zip.testzip() is None
        member_names = output_zip.namelist()
        assert len(member_names) == len(set(member_names))
        zip_sums = {line.split('  ', 1)[1]: line.split('  ', 1)[0] for line in output_zip.read('SHA256SUMS.txt').decode('ascii').splitlines()}
        assert set(zip_sums) == set(payloads)
        zip_scripts_bin = output_zip.read(f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.BIN')
        zip_scripts_arc = output_zip.read(f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.ARC')
        zip_entries, zip_data = load_archive_bytes(zip_scripts_bin, zip_scripts_arc)
        zip_scripts = {entry['name']: archive.unpack_entry(zip_data, entry) for entry in zip_entries}
        assert verify_scripts(script_entries, original_scripts, zip_scripts, script_changes, char_encoding) == script_checks
        for name, expected in zip_sums.items():
            assert sha256_bytes(output_zip.read(name)) == expected
        zip_font_bin = output_zip.read(f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.BIN')
        zip_font_arc = output_zip.read(f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.ARC')
        zip_font_entries, zip_font_data = load_archive_bytes(zip_font_bin, zip_font_arc)
        zip_fonts = {entry['name']: archive.unpack_entry(zip_font_data, entry) for entry in zip_font_entries}
        verify_font(original_fonts, zip_fonts, char_encoding, custom_map, rendered_cells, native)
    artifact = {'path': str(package_path), 'bytes': package_path.stat().st_size, 'sha256': sha256_file(package_path)}
    summary['artifact'] = artifact
    report_lines = [f'# {TITLE_NAME} 简体中文补丁验收', '', f"- 成品：`{package_path}`（{artifact['bytes']:,} B）", f"- SHA-256：`{artifact['sha256']}`", f'- 适用版本：本体 0 + 官方更新 {UPDATE_VERSION}；Build ID `{build_id}`', f"- 正文/选项/扉文：从 pretrans 原生解析 44,528 条唯一记录，人工译库全部命中；字节码回读 {script_checks['instructions_readback']:,} 条指令通过。", f"- 姓名窗：{planning_counts['nameplate_fields']:,} 个字段按译库姓名用法适配；动态 `%s`/`@GameLast` 位置和控制流写回核对。", f'- 系统文字：回填 {len(native_text_targets)} 个原生字符串、{len(csv_events)} 个 `sjistext.csv` 文本字段；姓名输入初始名保留为“橿野柘榴”。', f"- 字库：{font_counts['rendered_glyphs']:,} 个字格、{len(custom_map):,} 个扩展映射；颜色表与 atlas 尺寸静态回读通过。", '- 部署：Atmosphère LayeredFS + Build-ID ExeFS IPS；未包含游戏本体/密钥。', '- 运行：`runtime_tested: false`；未启动游戏或模拟器，软换行和实际显示仍待画面验证。', '- 排除：图片内字、影片字幕、调试菜单与 Switch 系统键盘；已核实资源中无用语辞典。']
    REPORT_PATH.write_text('\n'.join(report_lines) + '\n', encoding='utf-8')
    print(json.dumps({'package': str(package_path), **artifact, 'counts': summary['counts'], 'script_checks': script_checks, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    build()
