"""Build a PSV rePatch overlay for DIABOLIK LOVERS VANDEAD CARNIVAL."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import tempfile
import unicodedata
import zipfile
ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
SKILL_SCRIPTS = ROOT / '_tmp_kure_pretrans_fix_20261126' / 'pretrans-extractor' / 'scripts'
LOCAL_SITE_PACKAGES = ROOT / '_tmp_digit_py' / 'Lib' / 'site-packages'
if LOCAL_SITE_PACKAGES.is_dir():
    sys.path.insert(0, str(LOCAL_SITE_PACKAGES))
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(SKILL_SCRIPTS))
import vc_extract as vc
from bws_ffu_font import UF, glyph, read_uf, write_uf
from cpk_stream_repack import file_sha, repack as repack_cpk
from cpk import CPK
from fontTools.ttLib import TTFont
from PIL import ImageFont
from vc_system_zh import KEYHELP_TRANSLATIONS, SPEAKER_TRANSLATIONS, SYSTEM_TRANSLATIONS
TITLE_ID = 'PCSG00472'
TITLE = 'DIABOLIK LOVERS VANDEAD CARNIVAL'
VERSION = '0.2.9'
DEFAULT_SQLITE = Path(_ptp_config.value('input_81755c1ccb'))
DEFAULT_OUTPUT = Path(_ptp_config.value('input_246ec2593f'))
DEFAULT_FONT = Path(_ptp_config.value('input_bc85dac4b4'))
FONT_LAYOUT = {'advfont.ffu': (33, 27, 23, 27), 'msgfont.ffu': (37, 31, 26, 29), 'sysfont.ffu': (45, 29, 27, 31)}
GAME_FONT_LAYOUT = {'font/advfont24x30.ffu': (24, 24, 22, 24), 'font/advfont29x37.ffu': (32, 29, 27, 32)}
LETTER_SPACING_PIXELS = 4
MAX_LINE_CHARACTERS = 19
ASCII_FULLWIDTH = set((chr(code) for code in range(33, 127)))
NO_LINE_START_PUNCTUATION = set('，。！？、；：,.!?;:%)]}）】》」』〉〕〗〙〛’”’～—－-')
GBNB_FOOTER_SIZE = 64
TEXT = vc.TEXT
WAIT = vc.WAIT
SELECT = vc.SELECT
SPEAK = vc.SPEAK
DISPLAY_CONTROL = re.compile('#n|#[A-Za-z][A-Za-z0-9_]*(?:\\[[^\\]]*\\])?')

@dataclass
class TextPage:
    source: str
    translation: str
    pointer_fields: list[int]

@dataclass
class SpeakerLabel:
    source: str
    translation: str
    pointer_field: int

@dataclass
class ScriptFile:
    source_path: Path
    cpk_name: str
    data: bytes
    instructions: list[tuple[int, int, int, int]]
    pages: list[TextPage]
    speaker_labels: list[SpeakerLabel]

def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)

def clean_key(text: str) -> str:
    return vc.clean(vc.fix_punct(text)).replace('\u3000', '')

def restore_dynamic_names(source: str, translation: str) -> str:
    name2_count = source.count('#Name[2]')
    name1_count = source.count('#Name[1]')
    if name2_count:
        require(translation.count('唯') == name2_count, f'#Name[2] count mismatch: {source!r} -> {translation!r}')
    if name1_count:
        require(translation.count('小森') == name1_count, f'#Name[1] count mismatch: {source!r} -> {translation!r}')
    if name1_count:
        translation = translation.replace('小森', '#Name[1]', name1_count)
    if name2_count:
        translation = translation.replace('唯', '#Name[2]', name2_count)
    return translation

def wrap_display_text(text: str) -> str:
    output: list[str] = []
    current_width = 0
    cursor = 0

    def append_visible(segment: str) -> None:
        nonlocal current_width
        units = re.findall("[A-Za-z0-9][A-Za-z0-9'’.-]*|\\s+|.", segment)
        for unit in units:
            if unit.isspace():
                for character in unit:
                    if current_width == MAX_LINE_CHARACTERS:
                        output.append('#n')
                        current_width = 0
                    output.append(character)
                    current_width += 1
                continue
            if len(unit) <= MAX_LINE_CHARACTERS:
                if current_width and current_width + len(unit) > MAX_LINE_CHARACTERS:
                    while output and output[-1] == ' ':
                        output.pop()
                        current_width -= 1
                    output.append('#n')
                    current_width = 0
                for character in unit:
                    if current_width == MAX_LINE_CHARACTERS:
                        output.append('#n')
                        current_width = 0
                    output.append(character)
                    current_width += 1
                continue
            for character in unit:
                if current_width == MAX_LINE_CHARACTERS:
                    output.append('#n')
                    current_width = 0
                output.append(character)
                current_width += 1
    for match in DISPLAY_CONTROL.finditer(text):
        append_visible(text[cursor:match.start()])
        token = match.group(0)
        if token == '#n':
            output.append(token)
            current_width = 0
        elif token in ('#Name[1]', '#Name[2]'):
            name_width = 2 if token == '#Name[1]' else 1
            if current_width and current_width + name_width > MAX_LINE_CHARACTERS:
                output.append('#n')
                current_width = 0
            output.append(token)
            current_width += name_width
        else:
            output.append(token)
        cursor = match.end()
    append_visible(text[cursor:])
    wrapped = ''.join(output)
    lines = wrapped.split('#n')
    adjusted_lines = [lines[0]]
    for index in range(1, len(lines)):
        moved_punctuation = False
        while lines[index] and lines[index][0] in NO_LINE_START_PUNCTUATION:
            adjusted_lines[-1] += lines[index][0]
            lines[index] = lines[index][1:]
            moved_punctuation = True
        if not (moved_punctuation and (not lines[index])):
            adjusted_lines.append(lines[index])
    wrapped = '#n'.join(adjusted_lines)
    for line in adjusted_lines:
        content = line
        while content and content[-1] in NO_LINE_START_PUNCTUATION:
            content = content[:-1]
        require(max(display_line_lengths(content), default=0) <= MAX_LINE_CHARACTERS + 5, f'automatic line wrapping failed for {text!r}')
    return wrapped

def display_line_lengths(text: str) -> list[int]:
    lengths: list[int] = []
    width = 0
    cursor = 0
    for match in DISPLAY_CONTROL.finditer(text):
        width += len(text[cursor:match.start()])
        token = match.group(0)
        if token == '#n':
            lengths.append(width)
            width = 0
        elif token == '#Name[1]':
            width += 2
        elif token == '#Name[2]':
            width += 1
        cursor = match.end()
    width += len(text[cursor:])
    lengths.append(width)
    return lengths

def load_translations(archive_path: Path) -> tuple[dict[str, str], int]:
    require(archive_path.is_file(), f'SQLite translation archive not found: {archive_path}')
    with zipfile.ZipFile(archive_path) as archive:
        databases = [name for name in archive.namelist() if name.endswith('.sqlite')]
        require(len(databases) == 1, f'expected one SQLite database, got {len(databases)}')
        with tempfile.NamedTemporaryFile(suffix='.sqlite', delete=False) as temp:
            temp_path = Path(temp.name)
            temp.write(archive.read(databases[0]))
    translations: dict[str, str] = {}
    try:
        connection = sqlite3.connect(temp_path)
        try:
            rows = connection.execute('SELECT source, machineTrans FROM artificialtrans').fetchall()
        finally:
            connection.close()
    finally:
        temp_path.unlink(missing_ok=True)
    for source, packed in rows:
        values = json.loads(packed)
        translation = values.get('rengong')
        require(isinstance(source, str) and isinstance(translation, str) and translation, f'missing rengong translation for source {source!r}')
        key = clean_key(source)
        previous = translations.get(key)
        require(previous is None or previous == translation, f'conflicting SQLite translations for source key {key!r}')
        translations[key] = translation
    return (translations, len(rows))

def translate_line(source: str, translations: dict[str, str]) -> str:
    key = clean_key(source)
    require(key in translations, f'no machine translation for {key!r}')
    translation = restore_dynamic_names(source, translations[key])
    require('\x00' not in translation and '\r' not in translation and ('\n' not in translation), f'unsupported control character in translation {translation!r}')
    return wrap_display_text(translation)

def scan_script(path: Path, relative_to: Path, translations: dict[str, str], speaker_translations: dict[str, str]) -> ScriptFile:
    data = path.read_bytes()
    instructions = vc.instrs(data)
    require(bool(instructions), f'no STCM2L instructions in {path}')
    pages: list[TextPage] = []
    speaker_labels: list[SpeakerLabel] = []
    pending: list[tuple[int, str]] = []
    text_records = 0

    def flush() -> None:
        if not pending:
            return
        source = ''.join((text for _, text in pending))
        translation = translate_line(source, translations)
        pages.append(TextPage(source, translation, [field for field, _ in pending]))
        pending.clear()
    for offset, opcode, parameter_count, _length in instructions:
        if opcode == TEXT:
            parameters = vc.params(data, offset, parameter_count)
            require(bool(parameters), f'TEXT without parameters at {path}:{offset:#x}')
            text = vc.rec(data, parameters[0])
            require(text is not None, f'unreadable text record at {path}:{offset:#x}')
            text_records += 1
            if text.strip('\u3000 '):
                pending.append((offset + 16, text))
        elif opcode in (WAIT, SELECT):
            flush()
        elif opcode == SPEAK:
            parameters = vc.params(data, offset, parameter_count)
            require(len(parameters) == 1, f'unexpected SPEAK parameter count at {path}:{offset:#x}')
            source = vc.rec(data, parameters[0])
            require(source is not None, f'unreadable SPEAK label at {path}:{offset:#x}')
            if source:
                require(source in speaker_translations, f'missing manual speaker-label translation for {source!r}')
                translation = speaker_translations[source]
            else:
                translation = source
            speaker_labels.append(SpeakerLabel(source, translation, offset + 16))
    flush()
    return ScriptFile(source_path=path, cpk_name=(Path('script') / '1-scenario' / path.relative_to(relative_to)).as_posix(), data=data, instructions=instructions, pages=pages, speaker_labels=speaker_labels)

def collect_scripts(root: Path, translations: dict[str, str], speaker_translations: dict[str, str]) -> tuple[list[ScriptFile], int]:
    require(root.is_dir(), f'scenario directory not found: {root}')
    paths = sorted((path for path in root.rglob('*') if path.is_file() and path.suffix.lower() == '.dat'), key=lambda path: (vc.scene_key(str(path)), path.as_posix()))
    scripts = [scan_script(path, root, translations, speaker_translations) for path in paths]
    page_count = sum((len(script.pages) for script in scripts))
    text_count = sum((1 for script in scripts for _offset, opcode, _n, _length in script.instructions if opcode == TEXT))
    require(len(scripts) == 154, f'expected 154 scenario DATs, got {len(scripts)}')
    require(page_count == 17306, f'expected 17,306 dialogue pages, got {page_count}')
    require(text_count == 33076, f'expected 33,076 TEXT records, got {text_count}')
    return (scripts, text_count)

def parse_select(blob: bytes) -> tuple[list[tuple[str, str]], int, int, int, bytes]:
    require(len(blob) >= GBNB_FOOTER_SIZE, 'truncated dbXlsSelect.gbin')
    footer = len(blob) - GBNB_FOOTER_SIZE
    require(blob[footer:footer + 4] == b'GBNB', 'dbXlsSelect.gbin footer is not GBNB')
    row_count = int.from_bytes(blob[footer + 24:footer + 28], 'big')
    stride = int.from_bytes(blob[footer + 28:footer + 32], 'big')
    string_count = int.from_bytes(blob[footer + 40:footer + 44], 'big')
    pool_start = int.from_bytes(blob[footer + 44:footer + 48], 'big')
    require(row_count == 84 and stride == 56, f'unexpected choice table shape: {row_count}x{stride}')
    require(pool_start == row_count * stride + 64, f'unexpected GBNB string pool start: {pool_start:#x}')
    pool_end = pool_start
    strings: dict[int, str] = {}
    for _ in range(string_count):
        end = blob.find(b'\x00', pool_end, footer)
        require(end >= 0, 'unterminated dbXlsSelect string')
        strings[pool_end - pool_start] = blob[pool_end:end].decode('cp932')
        pool_end = end + 1
    require(all((value == 0 for value in blob[pool_end:footer])), 'unexpected bytes after GBNB strings')
    rows: list[tuple[str, str]] = []
    for index in range(row_count):
        group_offset = int.from_bytes(blob[index * stride:index * stride + 4], 'big')
        text_offset = int.from_bytes(blob[index * stride + 4:index * stride + 8], 'big')
        require(group_offset in strings and text_offset in strings, f'invalid option offsets at row {index}')
        rows.append((strings[group_offset], strings[text_offset]))
    return (rows, pool_start, pool_end, string_count, blob[pool_end:footer])

def rewrite_select(blob: bytes, translations: dict[str, str], encode_text) -> tuple[bytes, list[str]]:
    rows, pool_start, pool_end, string_count, padding = parse_select(blob)
    body = bytearray(blob[:pool_end])
    output_texts: list[str] = []
    stride = int.from_bytes(blob[len(blob) - GBNB_FOOTER_SIZE + 28:len(blob) - GBNB_FOOTER_SIZE + 32], 'big')
    for index, (_group, source) in enumerate(rows):
        translation = translate_line(source, translations)
        encoded = encode_text(translation)
        offset = len(body) - pool_start
        body[index * stride + 4:index * stride + 8] = offset.to_bytes(4, 'big')
        body.extend(encoded)
        body.append(0)
        output_texts.append(translation)
    footer = bytearray(blob[-GBNB_FOOTER_SIZE:])
    old_count = int.from_bytes(footer[40:44], 'big')
    footer[40:44] = (old_count + len(rows)).to_bytes(4, 'big')
    output = bytes(body) + padding + bytes(footer)
    reread_rows, _base, _end, new_count, _pad = parse_select(output)
    require(new_count == string_count + len(rows), 'GBNB string count did not update')
    require([group for group, _text in reread_rows] == [group for group, _text in rows], 'choice group identifiers changed')
    return (output, output_texts)
SYSTEM_CONTROL = re.compile('#n|#[A-Za-z][A-Za-z0-9_]*(?:\\[[^\\]]*\\])?')

def read_gstr(blob: bytes) -> dict[str, object]:
    require(len(blob) >= 64 and blob[:4] == b'GSTL', 'invalid GSTR header')
    header = struct.unpack_from('<16I', blob)
    require(header[1:5] == (1, 16, 4, 1) and header[5] == 64 and (header[7] == 12) and (header[8] == 3) and (header[12] == 4) and (not any(header[13:])), 'unexpected GSTR layout')
    base, row_count, stride, _column_count, row_end, string_count, pool = header[5:12]
    require(row_end == base + row_count * stride and pool == row_end + 12, 'unexpected GSTR table boundaries')
    strings: dict[int, str] = {}
    cursor = pool
    for _ in range(string_count):
        end = blob.find(b'\x00', cursor)
        require(end >= 0, 'unterminated GSTR string')
        strings[cursor - pool] = blob[cursor:end].decode('cp932')
        cursor = end + 1
    require(all((value == 0 for value in blob[cursor:])), 'unexpected GSTR trailing bytes')
    rows = []
    for index in range(row_count):
        key_offset, identifier, value_offset = struct.unpack_from('<3I', blob, base + index * stride)
        require(key_offset in strings and value_offset in strings, f'invalid GSTR offsets at row {index}')
        rows.append({'index': index, 'id': identifier, 'key': strings[key_offset], 'value': strings[value_offset], 'value_offset': value_offset})
    require(len({row['key'] for row in rows}) == row_count, 'duplicate GSTR key')
    return {'header': header, 'rows': rows, 'strings': strings, 'pool_end': cursor}

def rewrite_gstr(blob: bytes, translations: dict[str, str], encode_text) -> tuple[bytes, list[str]]:
    source = read_gstr(blob)
    rows = source['rows']
    keys = {row['key'] for row in rows}
    require(set(translations) <= keys, f'GSTR translations contain unknown keys: {sorted(set(translations) - keys)}')
    header = source['header']
    pool = header[11]
    output = bytearray(blob[:source['pool_end']])
    existing_offsets = {}
    for offset, text in source['strings'].items():
        encoded = text.encode('cp932')
        existing_offsets.setdefault(encoded, offset)
    appended_offsets: dict[bytes, int] = {}
    changed: list[str] = []
    for row in rows:
        key = row['key']
        if key not in translations:
            continue
        translation = translations[key]
        require('\x00' not in translation and '\r' not in translation and ('\n' not in translation), f'unsupported GSTR control character in {key}')
        original_controls = [token for token in SYSTEM_CONTROL.findall(row['value']) if token != '#n']
        target_controls = [token for token in SYSTEM_CONTROL.findall(translation) if token != '#n']
        require(original_controls == target_controls, f'system control-code mismatch in {key}: {original_controls!r} != {target_controls!r}')
        if translation == row['value']:
            continue
        encoded = encode_text(translation)
        require(b'\x00' not in encoded, f'NUL in translated GSTR value {key}')
        if encoded in existing_offsets:
            offset = existing_offsets[encoded]
        elif encoded in appended_offsets:
            offset = appended_offsets[encoded]
        else:
            offset = len(output) - pool
            appended_offsets[encoded] = offset
            output.extend(encoded)
            output.append(0)
        struct.pack_into('<I', output, header[5] + row['index'] * header[7] + 8, offset)
        changed.append(key)
    output.extend(blob[source['pool_end']:])
    struct.pack_into('<I', output, 40, header[10] + len(appended_offsets))
    rebuilt = bytes(output)
    check = read_gstr(rebuilt)
    require(len(check['rows']) == len(rows), 'GSTR row count changed')
    for before, after in zip(rows, check['rows']):
        require((before['index'], before['id'], before['key']) == (after['index'], after['id'], after['key']), 'GSTR row identity changed')
        expected_value = translations.get(before['key'], before['value'])
        if before['key'] not in changed:
            expected_value = before['value']
        else:
            expected_value = encode_text(expected_value).decode('cp932')
        require(after['value'] == expected_value, f"GSTR value readback mismatch for {before['key']}")
        if before['key'] not in changed:
            require(after['value_offset'] == before['value_offset'], f"untouched GSTR value pointer changed for {before['key']}")
    return (rebuilt, changed)

def read_cpk_members(path: Path, names: set[str]) -> dict[str, bytes]:
    archive = CPK(str(path))
    try:
        entries = {entry['name']: entry for entry in archive.entries}
        require(names <= set(entries), f'missing CPK members: {sorted(names - set(entries))}')
        return {name: archive.raw(entries[name]) for name in names}
    finally:
        archive.f.close()

def patch_default_name(blob: bytes, encode_text) -> tuple[bytes, int]:
    field_size = 8
    original_value = 'ユイ'.encode('cp932')
    original_field = original_value + b'\x00' * (field_size - len(original_value))
    surname = '小森'.encode('cp932')
    surname_field = surname + b'\x00' * (field_size - len(surname))
    positions = []
    cursor = 0
    while True:
        cursor = blob.find(original_field, cursor)
        if cursor < 0:
            break
        require(cursor >= 12 and struct.unpack_from('<3I', blob, cursor - 12) == (2, 1, field_size), 'unexpected default-name record layout')
        positions.append(cursor)
        cursor += len(original_field)
    require(blob.count(surname_field) == 1 and len(positions) == 2, f'unexpected default name fields: surname={blob.count(surname_field)}, given={len(positions)}')
    encoded = encode_text('唯')
    require(0 < len(encoded) <= field_size and b'\x00' not in encoded, 'translated default name exceeds native field capacity')
    replacement = encoded + b'\x00' * (field_size - len(encoded))
    output = bytearray(blob)
    for position in positions:
        output[position:position + field_size] = replacement
    patched = bytes(output)
    require(patched.count(replacement) >= len(positions) and original_field not in patched, 'default-name readback mismatch')
    return (patched, len(positions))

def source_character_inventory(catalog: Path) -> set[str]:
    characters: set[str] = set()
    script_root = catalog / 'script'
    for path in script_root.rglob('*'):
        if not path.is_file() or path.suffix.lower() != '.dat':
            continue
        data = path.read_bytes()
        if not data.startswith(b'STCM2L'):
            continue
        for offset, opcode, parameter_count, _length in vc.instrs(data):
            if opcode != TEXT:
                continue
            parameters = vc.params(data, offset, parameter_count)
            if not parameters:
                continue
            text = vc.rec(data, parameters[0])
            if text is not None:
                characters.update(text)
    for path in (catalog / 'database').rglob('*'):
        if not path.is_file():
            continue
        blob = path.read_bytes()
        if len(blob) >= GBNB_FOOTER_SIZE and blob[-GBNB_FOOTER_SIZE:-GBNB_FOOTER_SIZE + 4] == b'GBNB':
            footer = len(blob) - GBNB_FOOTER_SIZE
            count = int.from_bytes(blob[footer + 40:footer + 44], 'big')
            pool = int.from_bytes(blob[footer + 44:footer + 48], 'big')
            cursor = pool
            for _ in range(count):
                end = blob.find(b'\x00', cursor, footer)
                if end < 0:
                    break
                characters.update(blob[cursor:end].decode('cp932', errors='ignore'))
                cursor = end + 1
        else:
            for value in blob.split(b'\x00'):
                characters.update(value.decode('cp932', errors='ignore'))
    return characters

def code_for_character(character: str) -> int | None:
    try:
        encoded = character.encode('cp932')
    except UnicodeEncodeError:
        return None
    if len(encoded) == 1:
        code = encoded[0]
    elif len(encoded) == 2:
        code = int.from_bytes(encoded, 'big')
    else:
        return None
    return code if encoded.decode('cp932') == character else None

def fullwidth_render_characters(render_characters: set[str]) -> set[str]:
    punctuation = {character for character in render_characters if unicodedata.category(character).startswith('P')}
    return ASCII_FULLWIDTH | punctuation

def character_for_code(code: int) -> str | None:
    if code < 128:
        return None
    encoded = bytes((code,)) if code <= 255 else code.to_bytes(2, 'big')
    try:
        character = encoded.decode('cp932')
    except UnicodeDecodeError:
        return None
    if len(character) != 1 or code_for_character(character) != code:
        return None
    return character

def build_character_map(texts: list[str], fonts: list[UF], source_characters: set[str]) -> tuple[dict[str, str], dict[str, str], dict[str, object]]:
    characters = set(''.join(texts))
    shared_codes = set.intersection(*(set(font.mapping) for font in fonts))
    required: list[str] = []
    for character in sorted(characters, key=ord):
        if character in '\r\n\t':
            continue
        code = code_for_character(character)
        if code is None or code not in shared_codes:
            required.append(character)
    candidates: list[tuple[int, str]] = []
    widths = tuple((FONT_LAYOUT[name][3] for name in FONT_LAYOUT)) + tuple((GAME_FONT_LAYOUT[name][3] for name in GAME_FONT_LAYOUT))
    for code in shared_codes:
        character = character_for_code(code)
        if character is None or character in characters or character in source_characters:
            continue
        if any((font.glyphs[font.mapping[code]][0] != width for font, width in zip(fonts, widths))):
            continue
        candidates.append((code, character))
    candidates.sort(key=lambda row: (0 if row[0] >= 57344 else 1, row[0]))
    private_candidates = [row for row in candidates if row[0] >= 57344]
    require(len(private_candidates) >= len(required), f'not enough unused CP932 extension glyphs: need {len(required)}, have {len(private_candidates)}')
    character_map = {character: surrogate for character, (_code, surrogate) in zip(required, private_candidates)}
    inverse_map = {surrogate: character for character, surrogate in character_map.items()}
    require(len(inverse_map) == len(character_map), 'surrogate character collisions')
    stats = {'translated_unique_characters': len(characters), 'direct_font_characters': len(characters) - len(required), 'fallback_characters': len(required), 'unused_extension_slots': len(private_candidates), 'font_mapping_entries': len(shared_codes)}
    return (character_map, inverse_map, stats)

def encode_display(text: str, character_map: dict[str, str]) -> bytes:
    mapped = ''.join((character_map.get(character, character) for character in text))
    encoded = mapped.encode('cp932')
    require(encoded.decode('cp932') == mapped, f'CP932 round-trip failure for {text!r}')
    return encoded

def append_text_object(output: bytearray, text: bytes) -> int:
    if len(output) % 4:
        output.extend(b'\x00' * (-len(output) % 4))
    payload_length = len(text) + 1
    record_length = payload_length + 3 & ~3
    pointer = len(output)
    output.extend(struct.pack('<4I', 0, record_length // 4, 1, record_length))
    output.extend(text)
    output.append(0)
    output.extend(b'\x00' * (record_length - payload_length))
    return pointer

def add_letter_spacing(rendered: tuple[int, int, bytes], spacing: int, transparent_index: int) -> tuple[int, int, bytes]:
    width, height, pixels = rendered
    if not spacing:
        return rendered
    expanded_width = width + spacing
    source_stride = (width + 7) // 8 * 4
    target_stride = (expanded_width + 7) // 8 * 4
    transparent_byte = transparent_index << 4 | transparent_index
    output = bytearray()
    for row_index in range(height):
        source_row = pixels[row_index * source_stride:(row_index + 1) * source_stride]
        target_row = bytearray([transparent_byte] * target_stride)
        for x in range(width):
            pixel = source_row[x // 2]
            value = pixel >> 4 if x % 2 == 0 else pixel & 15
            index = x // 2
            if x % 2 == 0:
                target_row[index] = value << 4 | target_row[index] & 15
            else:
                target_row[index] = target_row[index] & 240 | value
        output.extend(target_row)
    return (expanded_width, height, bytes(output))

def fit_glyph_to_cell(rendered: tuple[int, int, bytes], cell_width: int, spacing: int, transparent_index: int) -> tuple[int, int, bytes]:
    source_width, height, source_pixels = rendered
    require(source_width <= cell_width, f'glyph width {source_width} exceeds target cell {cell_width}')
    output_width = cell_width + spacing
    source_stride = (source_width + 7) // 8 * 4
    output_stride = (output_width + 7) // 8 * 4
    transparent_byte = transparent_index << 4 | transparent_index
    output = bytearray([transparent_byte] * (output_stride * height))
    horizontal_offset = (cell_width - source_width) // 2
    for row_index in range(height):
        source_row = source_pixels[row_index * source_stride:(row_index + 1) * source_stride]
        output_start = row_index * output_stride
        for source_x in range(source_width):
            value = source_row[source_x // 2] >> 4 if source_x % 2 == 0 else source_row[source_x // 2] & 15
            output_x = horizontal_offset + source_x
            byte_index = output_start + output_x // 2
            if output_x % 2 == 0:
                output[byte_index] = value << 4 | output[byte_index] & 15
            else:
                output[byte_index] = output[byte_index] & 240 | value
    return (output_width, height, bytes(output))

def require_visible_glyph(record: tuple[int, int, bytes], transparent_index: int, font_name: str, character: str) -> None:
    _width, _height, pixels = record
    visible = any((value >> 4 != transparent_index or value & 15 != transparent_index for value in pixels))
    require(visible or character.isspace(), f'rendered glyph is blank in {font_name} for {character!r} (U+{ord(character):04X})')

def patch_script(script: ScriptFile, character_map: dict[str, str], inverse_map: dict[str, str]) -> tuple[bytes, dict[str, int]]:
    output = bytearray(script.data)
    empty_fields: list[int] = []
    for page in script.pages:
        primary = page.pointer_fields[0]
        pointer = append_text_object(output, encode_display(page.translation, character_map))
        struct.pack_into('<I', output, primary, pointer)
        empty_fields.extend(page.pointer_fields[1:])
    empty_pointer = None
    if empty_fields:
        empty_pointer = append_text_object(output, b'')
        for field in empty_fields:
            struct.pack_into('<I', output, field, empty_pointer)
    speaker_targets: dict[bytes, int] = {}
    for speaker in script.speaker_labels:
        if speaker.translation == speaker.source:
            continue
        encoded = encode_display(speaker.translation, character_map)
        pointer = speaker_targets.get(encoded)
        if pointer is None:
            pointer = append_text_object(output, encoded)
            speaker_targets[encoded] = pointer
        struct.pack_into('<I', output, speaker.pointer_field, pointer)
    patched = bytes(output)
    new_instructions = vc.instrs(patched)
    expected_shape = [(offset, opcode, count, length) for offset, opcode, count, length in script.instructions]
    actual_shape = [(offset, opcode, count, length) for offset, opcode, count, length in new_instructions]
    require(actual_shape == expected_shape, f'instruction stream changed in {script.cpk_name}')
    expected_pages = iter(script.pages)
    current: list[str] = []
    verified_pages = 0

    def verify_page() -> None:
        nonlocal verified_pages
        if not current:
            return
        expected = next(expected_pages)
        actual = ''.join(current)
        actual = ''.join((inverse_map.get(character, character) for character in actual))
        require(clean_key(actual) == clean_key(expected.translation), f'text readback mismatch in {script.cpk_name}: {actual!r} != {expected.translation!r}')
        verified_pages += 1
        current.clear()
    for offset, opcode, parameter_count, _length in new_instructions:
        if opcode == TEXT:
            parameters = vc.params(patched, offset, parameter_count)
            text = vc.rec(patched, parameters[0]) if parameters else None
            require(text is not None, f'patched TEXT pointer invalid in {script.cpk_name}:{offset:#x}')
            if text.strip('\u3000 '):
                current.append(text)
        elif opcode in (WAIT, SELECT):
            verify_page()
    verify_page()
    require(verified_pages == len(script.pages), f'page count changed in {script.cpk_name}')
    require(next(expected_pages, None) is None, f'unconsumed page in {script.cpk_name}')
    for speaker in script.speaker_labels:
        pointer, = struct.unpack_from('<I', patched, speaker.pointer_field)
        actual = vc.rec(patched, pointer)
        require(actual is not None, f'patched SPEAK pointer invalid in {script.cpk_name}')
        actual = ''.join((inverse_map.get(character, character) for character in actual))
        require(actual == speaker.translation, f'speaker-label readback mismatch in {script.cpk_name}: {actual!r} != {speaker.translation!r}')
    translated_speakers = sum((speaker.translation != speaker.source for speaker in script.speaker_labels))
    return (patched, {'pages': verified_pages, 'speaker_labels': len(script.speaker_labels), 'speaker_labels_translated': translated_speakers, 'empty_segments': len(empty_fields), 'bytes_added': len(patched) - len(script.data)})

def patch_fonts(font_directory: Path, output_directory: Path, font_path: Path, character_map: dict[str, str], render_characters: set[str]) -> dict[str, dict[str, int]]:
    require(font_path.is_file(), f'requested TTF font not found: {font_path}')
    with TTFont(font_path, fontNumber=0) as ttf:
        cmap = ttf.getBestCmap()
    fullwidth_characters = fullwidth_render_characters(render_characters)
    required_characters = (render_characters | fullwidth_characters) - set('\r\n\t')
    missing_from_ttf = [character for character in required_characters if ord(character) not in cmap or cmap[ord(character)] == '.notdef']
    require(not missing_from_ttf, f"requested TTF lacks characters: {''.join(sorted(missing_from_ttf, key=ord))}")
    output_directory.mkdir(parents=True, exist_ok=False)
    statistics: dict[str, dict[str, int]] = {}
    for name, (height, size, baseline, cell_width) in FONT_LAYOUT.items():
        source = font_directory / name
        font = read_uf(source.read_bytes())
        require(all((item[1] == height for item in font.glyphs)), f'unexpected glyph height in {name}')
        render_font = ImageFont.truetype(str(font_path), size)
        boxes = [render_font.getbbox(character, anchor='ls') for character in required_characters]
        minimum_baseline = max((-box[1] for box in boxes))
        maximum_baseline = min((height - box[3] for box in boxes))
        require(minimum_baseline <= maximum_baseline, f'Chinese glyphs do not fit {name}')
        baseline = min(max(baseline, minimum_baseline), maximum_baseline)
        glyphs = list(font.glyphs)
        for character in sorted(required_characters, key=ord):
            surrogate = character_map.get(character, character)
            code = code_for_character(surrogate)
            require(code is not None and code in font.mapping, f'font slot missing in {name} for {character!r} via {surrogate!r}')
            glyph_index = font.mapping[code]
            old_width = glyphs[glyph_index][0]
            transparent = font.prefix[3] if font.prefix else 0
            if character in fullwidth_characters:
                rendered = glyph(render_font, character, height, baseline, palette=font.prefix)
                if rendered[0] > cell_width:
                    glyphs[glyph_index] = add_letter_spacing(rendered, LETTER_SPACING_PIXELS, transparent)
                else:
                    glyphs[glyph_index] = fit_glyph_to_cell(rendered, cell_width, LETTER_SPACING_PIXELS, transparent)
            else:
                rendered = glyph(render_font, character, height, baseline, palette=font.prefix, advance_width=old_width)
                glyphs[glyph_index] = add_letter_spacing(rendered, LETTER_SPACING_PIXELS, transparent)
            require_visible_glyph(glyphs[glyph_index], transparent, name, character)
        updated = UF(font.header, font.prefix, font.footer, glyphs, dict(font.mapping))
        blob = write_uf(updated)
        check = read_uf(blob)
        require(check.mapping == font.mapping and check.glyphs == glyphs, f'FFU readback mismatch in {name}')
        require(write_uf(check) == blob, f'FFU round-trip mismatch in {name}')
        (output_directory / name).write_bytes(blob)
        statistics[name] = {'glyphs_replaced': len(required_characters), 'bytes': len(blob), 'ttf_size': size, 'baseline': baseline, 'letter_spacing_pixels': LETTER_SPACING_PIXELS}
    return statistics

def read_game_font(blob: bytes) -> UF:
    endian = '<' if blob[:2] == b'UF' else '>' if blob[:2] == b'FU' else None
    require(endian is not None and len(blob) >= 32, 'invalid GAME FFU header')
    range_count, = struct.unpack_from(endian + 'H', blob, 2)
    count, = struct.unpack_from(endian + 'I', blob, 4)
    end, ranges, table, pixels = struct.unpack_from(endian + '4I', blob, 16)
    require(32 <= ranges <= table <= pixels <= end <= len(blob), 'invalid GAME FFU boundaries')
    require((table - ranges) % 12 == 0 and pixels == table + count * 8, 'unexpected GAME FFU table layout')
    require(range_count == (table - ranges) // 12, 'GAME FFU range-count mismatch')
    glyphs = []
    last = 0
    for index in range(count):
        width, height, length, offset = struct.unpack_from(endian + 'BBHI', blob, table + index * 8)
        expected = (width + 7) // 8 * 4 * height
        require(offset == last and length in (expected, expected + 2), f'unexpected GAME FFU glyph layout at index {index}')
        glyphs.append((width, height, blob[pixels + offset:pixels + offset + length]))
        last += length
    require(last == end - pixels, 'GAME FFU bitmap length mismatch')
    mapping: dict[int, int] = {}
    prior = 0
    for position in range(ranges, table, 12):
        start, stop, first = struct.unpack_from(endian + '3I', blob, position)
        require(prior <= start < stop and first + stop - start <= count, 'invalid GAME FFU character map range')
        prior = stop
        mapping.update(((code, first + code - start) for code in range(start, stop)))
    require(set(mapping.values()) == set(range(count)), 'GAME FFU glyph indices are not bijective')
    font = UF(blob[:32], blob[32:ranges], blob[end:], glyphs, mapping)
    require(write_uf(font) == blob, 'GAME FFU source does not round-trip byte-for-byte')
    return font

def patch_game_fonts(source_fonts: dict[str, bytes], output_directory: Path, font_path: Path, character_map: dict[str, str], render_characters: set[str]) -> dict[str, dict[str, int]]:
    require(font_path.is_file(), f'requested TTF font not found: {font_path}')
    with TTFont(font_path, fontNumber=0) as ttf:
        cmap = ttf.getBestCmap()
    fullwidth_characters = fullwidth_render_characters(render_characters)
    required_characters = (render_characters | fullwidth_characters) - set('\r\n\t')
    missing_from_ttf = [character for character in required_characters if ord(character) not in cmap or cmap[ord(character)] == '.notdef']
    require(not missing_from_ttf, f"requested TTF lacks characters: {''.join(sorted(missing_from_ttf, key=ord))}")
    output_directory.mkdir(parents=True, exist_ok=False)
    statistics: dict[str, dict[str, int]] = {}
    for name, (height, size, nominal_baseline, cell_width) in GAME_FONT_LAYOUT.items():
        font = read_game_font(source_fonts[name])
        require(all((item[1] == height for item in font.glyphs)), f'unexpected glyph height in {name}')
        render_font = ImageFont.truetype(str(font_path), size)
        glyphs = list(font.glyphs)
        replaced = 0
        for character in sorted(required_characters, key=ord):
            surrogate = character_map.get(character, character)
            code = code_for_character(surrogate)
            require(code is not None and code in font.mapping, f'GAME font slot missing in {name} for {character!r} via {surrogate!r}')
            glyph_index = font.mapping[code]
            old_width, _old_height, old_pixels = glyphs[glyph_index]
            expected = (old_width + 7) // 8 * 4 * height
            extra = len(old_pixels) - expected
            require(extra in (0, 2), f'unexpected trailing glyph bytes in {name}:{glyph_index}')
            box = render_font.getbbox(character, anchor='ls')
            minimum_baseline = max(0, -box[1])
            maximum_baseline = min(height, height - box[3])
            require(minimum_baseline <= maximum_baseline, f'character does not fit GAME font height in {name}: {character!r}')
            baseline = min(max(nominal_baseline, minimum_baseline), maximum_baseline)
            transparent = font.prefix[3] if font.prefix else 0
            if character in fullwidth_characters:
                natural = glyph(render_font, character, height, baseline, palette=font.prefix)
                if natural[0] > cell_width:
                    rendered = add_letter_spacing(natural, LETTER_SPACING_PIXELS, transparent)
                else:
                    rendered = fit_glyph_to_cell(natural, cell_width, LETTER_SPACING_PIXELS, transparent)
            else:
                rendered = glyph(render_font, character, height, baseline, palette=font.prefix, advance_width=old_width)
                rendered = add_letter_spacing(rendered, LETTER_SPACING_PIXELS, transparent)
            glyphs[glyph_index] = (rendered[0], rendered[1], rendered[2] + old_pixels[expected:])
            require_visible_glyph(glyphs[glyph_index], transparent, name, character)
            replaced += 1
        updated = UF(font.header, font.prefix, font.footer, glyphs, dict(font.mapping))
        blob = write_uf(updated)
        check = read_game_font(blob)
        require(check.mapping == font.mapping and check.glyphs == glyphs, f'GAME FFU readback mismatch in {name}')
        require(write_uf(check) == blob, f'GAME FFU round-trip mismatch in {name}')
        (output_directory / Path(name).name).write_bytes(blob)
        statistics[name] = {'glyphs_replaced': replaced, 'bytes': len(blob), 'ttf_size': size, 'nominal_baseline': nominal_baseline, 'letter_spacing_pixels': LETTER_SPACING_PIXELS}
    return statistics

def package_readme() -> str:
    return f"{TITLE} PSV 日版简体中文剧情与系统提示补丁 v{VERSION}\n\n目标游戏：PSV 日版，Title ID {TITLE_ID}{_ptp_config.value('text_data_275f2ddcd8')}"

def package_readme_v02() -> str:
    return f"{TITLE} PSV 日版简体中文剧情与系统提示测试补丁 v{VERSION}\n\n适用游戏：PSV 日版，Title ID {TITLE_ID}{_ptp_config.value('text_data_4fee08072d')}"

def package_readme_v025() -> str:
    return f"{TITLE} PSV 日版简体中文剧情与系统提示补丁 v{VERSION}\n\n目标游戏：PSV 日版，Title ID {TITLE_ID}{_ptp_config.value('text_data_10705af2cc')}"

def package_readme_v029() -> str:
    return f"{TITLE} PSV 日版简体中文剧情与系统提示补丁 v{VERSION}\n\n目标游戏：PSV 日版，Title ID {TITLE_ID}{_ptp_config.value('text_data_6635c65a1a')}"

def sha256_file(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def build(args: argparse.Namespace) -> dict[str, object]:
    work = args.work.resolve(strict=True)
    game_cpk = work / 'dec' / 'data' / 'GAME.cpk'
    system_cpk = work / 'dec' / 'data' / 'SYSTEM.cpk'
    scenario_root = work / 'game' / 'script' / '1-scenario'
    select_path = work / 'game' / 'database' / 'data' / 'dbXlsSelect.gbin'
    font_directory = work / 'system' / 'window' / 'font'
    for path in (game_cpk, system_cpk, scenario_root, select_path, font_directory, work / 'catalog'):
        require(path.exists(), f'required extracted resource missing: {path}')
    build_root = work / f'patch_v{VERSION}'
    suffix = 2
    while build_root.exists():
        build_root = work / f'patch_v{VERSION}_retry{suffix}'
        suffix += 1
    build_root.mkdir()
    translations, database_rows = load_translations(args.sqlite.resolve(strict=True))
    print(f'Loaded {database_rows} SQLite translations ({len(translations)} normalized keys).', flush=True)
    scripts, source_text_records = collect_scripts(scenario_root, translations, SPEAKER_TRANSLATIONS)
    dialogue_pages = [page for script in scripts for page in script.pages]
    speaker_labels = [label for script in scripts for label in script.speaker_labels]
    observed_speaker_labels = {label.source for label in speaker_labels if label.source}
    require(observed_speaker_labels == set(SPEAKER_TRANSLATIONS), f'speaker-label coverage mismatch: missing={sorted(observed_speaker_labels - set(SPEAKER_TRANSLATIONS))}, extra={sorted(set(SPEAKER_TRANSLATIONS) - observed_speaker_labels)}')
    speaker_labels_translated = sum((label.source != label.translation for label in speaker_labels))
    print(f'Matched {len(scripts)} DATs, {len(dialogue_pages)} dialogue pages, {source_text_records} TEXT records.', flush=True)
    print(f'Matched {len(speaker_labels)} speaker-label records; translated {speaker_labels_translated}.', flush=True)
    fixed_members = read_cpk_members(game_cpk, {'database/string/strSystem.gstr', 'database/string/strKeyHelp.gstr', 'script/0-init/0-init.DAT'} | set(GAME_FONT_LAYOUT))
    system_table = read_gstr(fixed_members['database/string/strSystem.gstr'])
    keyhelp_table = read_gstr(fixed_members['database/string/strKeyHelp.gstr'])
    system_keys = {row['key'] for row in system_table['rows']}
    keyhelp_keys = {row['key'] for row in keyhelp_table['rows']}
    require(set(SYSTEM_TRANSLATIONS) == system_keys, f'system translation coverage mismatch: missing={sorted(system_keys - set(SYSTEM_TRANSLATIONS))}, extra={sorted(set(SYSTEM_TRANSLATIONS) - system_keys)}')
    require(set(KEYHELP_TRANSLATIONS) == keyhelp_keys, f'key-help translation coverage mismatch: missing={sorted(keyhelp_keys - set(KEYHELP_TRANSLATIONS))}, extra={sorted(set(KEYHELP_TRANSLATIONS) - keyhelp_keys)}')
    select_source = select_path.read_bytes()
    option_rows, _base, _pool_end, _string_count, _padding = parse_select(select_source)
    option_translations = [translate_line(source, translations) for _group, source in option_rows]
    require(len(option_rows) == 84, f'expected 84 choices, got {len(option_rows)}')
    targets = [page.translation for page in dialogue_pages] + option_translations + [label.translation for label in speaker_labels] + list(SYSTEM_TRANSLATIONS.values()) + list(KEYHELP_TRANSLATIONS.values()) + ['小森唯']
    render_characters: set[str] = set()
    for text in targets:
        render_characters.update(SYSTEM_CONTROL.sub('', text))
    render_characters.difference_update('\r\n\t')
    fullwidth_characters = fullwidth_render_characters(render_characters)
    system_fonts = [read_uf((font_directory / name).read_bytes()) for name in FONT_LAYOUT]
    game_fonts = {name: read_game_font(fixed_members[name]) for name in GAME_FONT_LAYOUT}
    original_fonts = system_fonts + [game_fonts[name] for name in GAME_FONT_LAYOUT]
    source_characters = source_character_inventory(work / 'catalog')
    character_map, inverse_map, font_map_stats = build_character_map(targets, original_fonts, source_characters)
    print(f'Assigned {len(character_map)} missing glyphs to unused CP932 extension slots.', flush=True)
    replacement_root = build_root / 'replacement'
    game_replacement_root = replacement_root / 'game'
    output_scripts: dict[str, Path] = {}
    script_stats: Counter[str] = Counter()
    for script in scripts:
        patched, stats = patch_script(script, character_map, inverse_map)
        destination = game_replacement_root / script.cpk_name.removeprefix('script/')
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(patched)
        output_scripts[script.cpk_name] = destination
        script_stats.update(stats)
    patched_init, default_name_fields = patch_default_name(fixed_members['script/0-init/0-init.DAT'], lambda text: encode_display(text, character_map))
    init_destination = game_replacement_root / 'script' / '0-init' / '0-init.DAT'
    init_destination.parent.mkdir(parents=True, exist_ok=True)
    init_destination.write_bytes(patched_init)
    output_scripts['script/0-init/0-init.DAT'] = init_destination
    option_destination = game_replacement_root / 'database' / 'data' / 'dbXlsSelect.gbin'
    option_destination.parent.mkdir(parents=True, exist_ok=True)
    patched_select, _ = rewrite_select(select_source, translations, lambda text: encode_display(text, character_map))
    patched_option_rows, _base, _end, _count, _padding = parse_select(patched_select)
    option_readback = [''.join((inverse_map.get(character, character) for character in text)) for _group, text in patched_option_rows]
    require(option_readback == option_translations, 'choice table translation readback mismatch')
    option_destination.write_bytes(patched_select)
    output_scripts['database/data/dbXlsSelect.gbin'] = option_destination
    string_destination = game_replacement_root / 'database' / 'string'
    string_destination.mkdir(parents=True, exist_ok=True)
    patched_system_strings, system_string_changes = rewrite_gstr(fixed_members['database/string/strSystem.gstr'], SYSTEM_TRANSLATIONS, lambda text: encode_display(text, character_map))
    patched_keyhelp, keyhelp_changes = rewrite_gstr(fixed_members['database/string/strKeyHelp.gstr'], KEYHELP_TRANSLATIONS, lambda text: encode_display(text, character_map))
    system_strings_path = string_destination / 'strSystem.gstr'
    keyhelp_path = string_destination / 'strKeyHelp.gstr'
    system_strings_path.write_bytes(patched_system_strings)
    keyhelp_path.write_bytes(patched_keyhelp)
    output_scripts['database/string/strSystem.gstr'] = system_strings_path
    output_scripts['database/string/strKeyHelp.gstr'] = keyhelp_path
    require(script_stats['pages'] == len(dialogue_pages), 'dialogue page readback count mismatch')
    require(default_name_fields == 2, 'default-name field count changed')
    print(f'Patched {len(scripts)} scenario DATs, {len(option_rows)} choices, {speaker_labels_translated} speaker labels, {len(system_string_changes)} system strings, {len(keyhelp_changes)} help labels, and {default_name_fields} default-name fields.', flush=True)
    font_replacement_root = replacement_root / 'system' / 'window' / 'font'
    font_stats = patch_fonts(font_directory, font_replacement_root, args.font, character_map, render_characters)
    system_replacements = {f'window/font/{name}': font_replacement_root / name for name in FONT_LAYOUT}
    game_font_replacement_root = replacement_root / 'game' / 'font'
    game_font_stats = patch_game_fonts(fixed_members, game_font_replacement_root, args.font, character_map, render_characters)
    for name in GAME_FONT_LAYOUT:
        output_scripts[name] = game_font_replacement_root / Path(name).name
    overlay_root = build_root / 'rePatch' / TITLE_ID
    data_directory = overlay_root / 'data'
    data_directory.mkdir(parents=True)
    game_replacements = {name: path for name, path in output_scripts.items()}
    print('Repacking GAME.cpk and verifying all untouched members...', flush=True)
    game_report = repack_cpk(game_cpk, data_directory / 'GAME.cpk', game_replacements)
    print('Repacking SYSTEM.cpk and verifying font members...', flush=True)
    system_report = repack_cpk(system_cpk, data_directory / 'SYSTEM.cpk', system_replacements)
    output_directory = args.output.resolve()
    output_directory.mkdir(parents=True, exist_ok=True)
    output_archive = output_directory / f'{TITLE}_简体中文剧情与系统提示补丁_v{VERSION}_PSV-JP.zip'
    require(not output_archive.exists(), f'refusing to overwrite existing patch: {output_archive}')
    manifest: dict[str, object] = {'title': TITLE, 'platform': 'PS Vita / PSV-JP', 'title_id': TITLE_ID, 'version': VERSION, 'scope': 'dialogue, narration, story choices, speaker nameplates, system strings, button help, and default heroine name', 'translation_source': 'SQLite machineTrans.rengong for story text; manual translations for speaker nameplates, system strings, and button help', 'translation_rows': len(dialogue_pages) + len(option_rows) + speaker_labels_translated + len(system_string_changes) + len(keyhelp_changes), 'dialogue_pages': len(dialogue_pages), 'choice_rows': len(option_rows), 'system_string_rows': len(system_table['rows']), 'system_string_rows_changed': len(system_string_changes), 'button_help_rows': len(keyhelp_table['rows']), 'button_help_rows_changed': len(keyhelp_changes), 'source_dat_files': len(scripts), 'default_name': {'source': '小森ユイ', 'target': '小森唯', 'fixed_fields_updated': default_name_fields}, 'source_text_records': source_text_records, 'preserved_dynamic_names': {'#Name[2]': 265, '#Name[1]': 3}, 'speaker_nameplate_records': len(speaker_labels), 'speaker_nameplate_records_translated': speaker_labels_translated, 'speaker_nameplate_unique_labels': len(observed_speaker_labels), 'automatic_wrap_characters': MAX_LINE_CHARACTERS, 'system_string_auto_wrap': False, 'letter_spacing_pixels': LETTER_SPACING_PIXELS, 'ascii_fullwidth_glyphs': len(ASCII_FULLWIDTH), 'translated_punctuation_fullwidth_glyphs': len(fullwidth_characters - ASCII_FULLWIDTH), 'font_fallback': font_map_stats, 'font_family': 'LXGW WenKai', 'requested_font_asset': '霞鹜文楷', 'font_sizes_match_original': True, 'font_files': font_stats, 'game_font_files': game_font_stats, 'runtime_font_resources': [f'GAME.cpk:{name}' for name in GAME_FONT_LAYOUT], 'game_cpk': game_report, 'system_cpk': system_report, 'runtime_tested': False, 'system_string_tables_translated': True, 'button_help_translated': True, 'menu_image_text_translated': False, 'menus_ui_and_image_text_translated': False}
    manifest_path = build_root / 'PATCH_MANIFEST.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = package_readme_v029()
    with zipfile.ZipFile(output_archive, 'x', allowZip64=True, compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(overlay_root.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(build_root).as_posix(), compress_type=zipfile.ZIP_STORED)
        archive.writestr('README_简体中文.txt', readme.encode('utf-8-sig'), compress_type=zipfile.ZIP_STORED)
        archive.writestr('PATCH_MANIFEST.json', manifest_path.read_bytes(), compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(output_archive) as archive:
        bad_member = archive.testzip()
        require(bad_member is None, f'ZIP CRC check failed for {bad_member}')
        required_members = {f'rePatch/{TITLE_ID}/data/GAME.cpk', f'rePatch/{TITLE_ID}/data/SYSTEM.cpk', 'README_简体中文.txt', 'PATCH_MANIFEST.json'}
        require(required_members <= set(archive.namelist()), 'patch ZIP is missing required payloads')
        require(len(archive.namelist()) == len(set(archive.namelist())), 'duplicate ZIP member')
    final_info = {'path': str(output_archive), 'bytes': output_archive.stat().st_size, 'sha256': sha256_file(output_archive), 'runtime_tested': False}
    manifest['archive'] = final_info
    sidecar = output_archive.with_suffix('.manifest.json')
    sidecar.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(final_info, ensure_ascii=False), flush=True)
    return manifest

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_6b41e31f16'))
    parser.add_argument('--sqlite', type=Path, default=DEFAULT_SQLITE)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    args = parser.parse_args()
    result = build(args)
    print(json.dumps({'archive': result['archive'], 'translation_rows': result['translation_rows'], 'font_fallback': result['font_fallback'], 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
