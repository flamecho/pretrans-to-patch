from __future__ import annotations
import argparse
import collections
import csv
import ctypes
import hashlib
import json
import re
import shutil
import sqlite3
import struct
import unicodedata
import zlib
from copy import copy
from pathlib import Path
import pefile
from fontTools.ttLib import TTFont
from livemaker.archive import LMArchive
from livemaker.lsb.lmscript import LMScript
from livemaker.lsb.novel import TWdChar, TWdOpeEvent, TWdOpeReturn
TITLE = '[PC-JP]ナタリア'
EXPECTED_SOURCE_SHA256 = '3eec3be2529cbb069c122b2d1a1d42cedad5fc7ad122d88b849cc11433e85d97'
SOURCE_STORY = '00000005.lsb'
HOOK_DLL_NAME = 'NataliaTextHook.dll'
FONT_FILENAME = 'Natalia-LXGW-WenKai.ttf'
FONT_FAMILY = 'LXGW WenKai Natal'
FONT_PUA_START = 57344
FONT_PUA_LIMIT = 63743
FONT_SIZE = 32
MESSAGE_WIDTH = 670
MESSAGE_HEIGHT = 200
LINE_SPACING = 4
MAX_PAGE_LINES = 5
FONT_SOURCE_DEFAULT = Path(__file__).resolve().parents[1] / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'

class Size(ctypes.Structure):
    _fields_ = [('cx', ctypes.c_long), ('cy', ctypes.c_long)]

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def normalize_source(text: str) -> str:
    return re.sub('\\s+', '', text)

def read_translation_db(path: Path) -> tuple[dict[str, list[tuple[int, str, str]]], int]:
    connection = sqlite3.connect(path)
    try:
        raw_rows = connection.execute('select id, source, machineTrans from artificialtrans order by id').fetchall()
    finally:
        connection.close()
    by_source: dict[str, list[tuple[int, str, str]]] = collections.defaultdict(list)
    translated_rows = 0
    for row_id, source, machine_trans in raw_rows:
        values = json.loads(machine_trans or '{}')
        translated = values.get('rengong', '')
        if translated:
            translated_rows += 1
        by_source[normalize_source(source)].append((row_id, source, translated))
    return (by_source, translated_rows)

def read_audit_rows(audit_dir: Path) -> list[dict]:
    rows_path = audit_dir / 'rows.jsonl'
    rows = [json.loads(line) for line in rows_path.read_text(encoding='utf-8').splitlines()]
    if not rows:
        raise ValueError('The extraction audit contains no rows')
    return rows

def match_translation(by_source: dict[str, list[tuple[int, str, str]]], source: str, selector: object) -> tuple[int, str, str]:
    matches = by_source.get(normalize_source(source), [])
    if len(matches) != 1 or not matches[0][2]:
        raise ValueError(f'Translation lookup failed at {selector}: {len(matches)} candidates')
    return matches[0]

def is_opening_punctuation(character: str) -> bool:
    return unicodedata.category(character) in ('Ps', 'Pi') or ord(character) in {8216, 8220, 12300, 12302, 12304}

def is_closing_punctuation(character: str) -> bool:
    return unicodedata.category(character) in ('Pe', 'Pf') or ord(character) in {8230, 12289, 12290, 65104, 65105, 65106, 65108, 65109, 65110, 65111, 65119, 65120, 65292, 65294, 65281, 65306, 65307, 65311, 65377, 65380}

def strip_display_name(row: dict, translated: str) -> str:
    runs = row.get('runs') or []
    if not runs or not runs[0][0]:
        return translated
    source_body = runs[0][1]
    if not source_body or not is_opening_punctuation(source_body[0]):
        raise ValueError(f"Unexpected named segment shape at {row['source']}")
    quote_index = next((index for index, char in enumerate(translated) if is_opening_punctuation(char)), None)
    if quote_index is None:
        raise ValueError(f"Translated speaker label is not followed by dialogue at {row['source']}")
    return translated[quote_index:]

def build_translations(rows: list[dict], by_source: dict[str, list[tuple[int, str, str]]]) -> tuple[list[dict], dict[str, int]]:
    prepared = []
    counts = collections.Counter()
    for row in rows:
        kind = row['kind']
        if kind not in ('segment', 'merged', 'choice'):
            continue
        source = row['text']
        row_id, database_source, translated = match_translation(by_source, source, row.get('source'))
        counts[kind] += 1
        prepared.append({**row, 'translation_id': row_id, 'database_source': database_source, 'database_target': translated, 'target_text': strip_display_name(row, translated) if kind == 'segment' else translated})
    return (prepared, dict(counts))

def make_pua_map(translated_rows: list[dict]) -> dict[str, str]:
    characters = set()
    for row in translated_rows:
        if row['kind'] in ('segment', 'choice'):
            characters.update(row['target_text'])
    missing = []
    for character in characters:
        try:
            encoded = character.encode('cp932')
            if encoded.decode('cp932') != character:
                missing.append(character)
        except UnicodeEncodeError:
            missing.append(character)
    missing.sort(key=ord)
    end = FONT_PUA_START + len(missing) - 1
    if missing and end > FONT_PUA_LIMIT:
        raise ValueError(f'The target text needs {len(missing)} PUA slots; only {FONT_PUA_LIMIT - FONT_PUA_START + 1} exist')
    mapping = {character: chr(FONT_PUA_START + index) for index, character in enumerate(missing)}
    for original, placeholder in mapping.items():
        encoded = placeholder.encode('cp932')
        if len(encoded) != 2 or not 240 <= encoded[0] <= 249 or encoded.decode('cp932') != placeholder:
            raise ValueError(f'Windows CP932 private-use encoding is unavailable for U+{ord(placeholder):04X}')
        if original in characters and placeholder in characters:
            raise ValueError(f'Source text already uses the allocated private-use character U+{ord(placeholder):04X}')
    return mapping

def map_text(text: str, pua_map: dict[str, str]) -> str:
    mapped = ''.join((pua_map.get(character, character) for character in text))
    mapped.encode('cp932')
    if any((ord(character) < 32 and character not in '\n\t' for character in mapped)):
        raise ValueError('A translation contains a control character')
    return mapped

def set_font_name_record(record, value: str) -> None:
    record.string = value.encode(record.getEncoding())

def create_local_font(source: Path, output: Path, pua_map: dict[str, str]) -> dict:
    font = TTFont(source)
    source_cmap = font.getBestCmap()
    aliases = {}
    for original, placeholder in pua_map.items():
        glyph_name = source_cmap.get(ord(original))
        if glyph_name is None:
            raise ValueError(f'The required font does not contain {original!r} U+{ord(original):04X}')
        aliases[ord(placeholder)] = glyph_name
    for table in font['cmap'].tables:
        if table.isUnicode():
            table.cmap.update(aliases)
    names = {1: FONT_FAMILY, 2: 'Regular', 4: f'{FONT_FAMILY} Regular', 6: 'LXGWWenKaiNatal-Regular', 16: FONT_FAMILY, 17: 'Regular'}
    for record in font['name'].names:
        if record.nameID in names:
            set_font_name_record(record, names[record.nameID])
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)
    font.close()
    check = TTFont(output)
    cmap = check.getBestCmap()
    missing = [placeholder for placeholder in pua_map.values() if ord(placeholder) not in cmap]
    if missing:
        raise ValueError(f'The generated font lacks {len(missing)} PUA aliases')
    check.close()
    return {'family': FONT_FAMILY, 'file': output.name, 'bytes': output.stat().st_size, 'sha256': sha256_file(output), 'source_sha256': sha256_file(source), 'pua_aliases': len(pua_map), 'pua_start': f'U+{FONT_PUA_START:04X}' if pua_map else None, 'pua_end': f'U+{FONT_PUA_START + len(pua_map) - 1:04X}' if pua_map else None}

def measure_gdi(font_path: Path, characters: set[str]) -> dict[str, int]:
    gdi = ctypes.WinDLL('gdi32', use_last_error=True)
    gdi.AddFontResourceExW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    gdi.AddFontResourceExW.restype = ctypes.c_int
    gdi.RemoveFontResourceExW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    gdi.RemoveFontResourceExW.restype = ctypes.c_bool
    gdi.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi.CreateCompatibleDC.restype = ctypes.c_void_p
    gdi.CreateFontW.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_wchar_p]
    gdi.CreateFontW.restype = ctypes.c_void_p
    gdi.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi.SelectObject.restype = ctypes.c_void_p
    gdi.GetTextExtentPoint32W.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(Size)]
    gdi.GetTextExtentPoint32W.restype = ctypes.c_bool
    gdi.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi.DeleteObject.restype = ctypes.c_bool
    gdi.DeleteDC.argtypes = [ctypes.c_void_p]
    gdi.DeleteDC.restype = ctypes.c_bool
    if not gdi.AddFontResourceExW(str(font_path), 16, None):
        raise OSError(ctypes.get_last_error(), f'GDI rejected {font_path}')
    dc = gdi.CreateCompatibleDC(None)
    if not dc:
        gdi.RemoveFontResourceExW(str(font_path), 16, None)
        raise OSError(ctypes.get_last_error(), 'CreateCompatibleDC failed')
    font_handle = gdi.CreateFontW(-FONT_SIZE, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0, FONT_FAMILY)
    if not font_handle:
        gdi.DeleteDC(dc)
        gdi.RemoveFontResourceExW(str(font_path), 16, None)
        raise OSError(ctypes.get_last_error(), 'CreateFontW failed')
    old_font = gdi.SelectObject(dc, font_handle)
    widths = {}
    try:
        for character in sorted(characters, key=ord):
            if ord(character) > 65535:
                raise ValueError(f'Supplementary character U+{ord(character):X} is not supported by this writer')
            size = Size()
            if not gdi.GetTextExtentPoint32W(dc, character, 1, ctypes.byref(size)):
                raise OSError(ctypes.get_last_error(), f'GDI measurement failed for U+{ord(character):04X}')
            widths[character] = size.cx
    finally:
        gdi.SelectObject(dc, old_font)
        gdi.DeleteObject(font_handle)
        gdi.DeleteDC(dc)
        gdi.RemoveFontResourceExW(str(font_path), 16, None)
    return widths

def wrap_text(text: str, widths: dict[str, int], max_width: int) -> list[str]:
    output = []
    for paragraph in text.split('\n'):
        line = ''
        line_width = 0
        for character in paragraph:
            character_width = widths[character]
            if line and line_width + character_width > max_width:
                if is_opening_punctuation(line[-1]) and len(line) > 1:
                    opening = line[-1]
                    line = line[:-1]
                    output.append(line)
                    line = opening
                    line_width = widths[opening]
                elif is_closing_punctuation(character) and len(line) > 1:
                    previous = line[-1]
                    line = line[:-1]
                    output.append(line)
                    line = previous
                    line_width = widths[previous]
                else:
                    output.append(line)
                    line = ''
                    line_width = 0
            line += character
            line_width += character_width
        if line:
            output.append(line)
    return output or ['']

def collect_layout(prepared: list[dict], pua_map: dict[str, str], widths: dict[str, int]) -> tuple[dict[tuple[str, int, int], list[dict]], dict]:
    segments_by_page: dict[tuple[str, int, int], list[dict]] = collections.defaultdict(list)
    maximum_width = 0
    maximum_line = ''
    page_line_counts = {}
    for row in prepared:
        if row['kind'] not in ('segment', 'choice'):
            continue
        mapped_text = map_text(row['target_text'], pua_map)
        mapped_characters = set(mapped_text.replace('\n', ''))
        if not mapped_characters.issubset(widths):
            missing = mapped_characters.difference(widths)
            raise ValueError(f'No GDI metrics for characters: {sorted(missing, key=ord)}')
        lines = wrap_text(mapped_text, widths, MESSAGE_WIDTH)
        line_widths = [sum((widths[character] for character in line)) for line in lines]
        if max(line_widths, default=0) > MESSAGE_WIDTH:
            raise ValueError(f"A line exceeds the {MESSAGE_WIDTH}px message width at {row.get('source')}")
        if line_widths and max(line_widths) > maximum_width:
            maximum_width = max(line_widths)
            maximum_line = max(lines, key=lambda line: sum((widths[character] for character in line)))
        row['mapped_target'] = mapped_text
        row['wrapped_lines'] = lines
        row['line_widths'] = line_widths
        if row['kind'] == 'segment':
            source_file, command_line, page_index = row['source']
            page_key = (source_file, command_line, page_index)
            segments_by_page[page_key].append(row)
    for page_key, segments in segments_by_page.items():
        segments.sort(key=lambda row: row['glyph_start'])
        line_count = sum((len(row['wrapped_lines']) for row in segments))
        page_line_counts[page_key] = line_count
        if line_count > MAX_PAGE_LINES:
            raise ValueError(f'Page {page_key} needs {line_count} lines; source capacity is {MAX_PAGE_LINES}')
    page_count = len(page_line_counts)
    return (segments_by_page, {'font_family': FONT_FAMILY, 'font_size_px': FONT_SIZE, 'message_width_px': MESSAGE_WIDTH, 'message_height_px': MESSAGE_HEIGHT, 'line_spacing_px': LINE_SPACING, 'maximum_page_lines': max(page_line_counts.values(), default=0), 'maximum_allowed_page_lines': MAX_PAGE_LINES, 'pages_checked': page_count, 'pages_overflowing': sum((count > MAX_PAGE_LINES for count in page_line_counts.values())), 'maximum_line_width_px': maximum_width, 'maximum_line_width_text': maximum_line, 'width_source': 'Windows GDI GetTextExtentPoint32W after AddFontResourceExW(FR_PRIVATE)', 'page_height_check_px': MAX_PAGE_LINES * FONT_SIZE + (MAX_PAGE_LINES - 1) * LINE_SPACING})

def align_up(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment

def inject_static_import(pe_prefix: bytes, dll_name: str, function_name: str) -> tuple[bytes, dict]:
    pe = pefile.PE(data=pe_prefix, fast_load=False)
    if pe.FILE_HEADER.Machine != 332:
        raise ValueError('The LiveMaker executable is not x86')
    if pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_BOUND_IMPORT']].VirtualAddress:
        raise ValueError('Bound imports need a separate compatibility review')
    imports = list(pe.DIRECTORY_ENTRY_IMPORT)
    section_alignment = pe.OPTIONAL_HEADER.SectionAlignment
    file_alignment = pe.OPTIONAL_HEADER.FileAlignment
    data_section_va = align_up(max((section.VirtualAddress + max(section.Misc_VirtualSize, section.SizeOfRawData) for section in pe.sections)), section_alignment)
    data_section_raw_pointer = align_up(len(pe_prefix), file_alignment)
    descriptor_count = len(imports) + 2
    descriptor_bytes = descriptor_count * 20
    lookup_offset = align_up(descriptor_bytes, 4)
    lookup_rva = data_section_va + lookup_offset
    iat_offset = lookup_offset + 8
    iat_rva = data_section_va + iat_offset
    name_offset = iat_offset + 8
    name_rva = data_section_va + name_offset
    dll_name_bytes = dll_name.encode('ascii') + b'\x00'
    hint_offset = align_up(name_offset + len(dll_name_bytes), 2)
    hint_rva = data_section_va + hint_offset
    function_bytes = function_name.encode('ascii') + b'\x00'
    content = bytearray(hint_offset + 2 + len(function_bytes))
    for index, entry in enumerate(imports):
        fields = entry.struct
        struct.pack_into('<IIIII', content, index * 20, int(fields.OriginalFirstThunk), int(fields.TimeDateStamp), int(fields.ForwarderChain), int(fields.Name), int(fields.FirstThunk))
    new_descriptor_offset = len(imports) * 20
    struct.pack_into('<IIIII', content, new_descriptor_offset, lookup_rva, 0, 0, name_rva, iat_rva)
    struct.pack_into('<II', content, lookup_offset, hint_rva, 0)
    struct.pack_into('<II', content, iat_offset, hint_rva, 0)
    content[name_offset:name_offset + len(dll_name_bytes)] = dll_name_bytes
    struct.pack_into('<H', content, hint_offset, 0)
    content[hint_offset + 2:hint_offset + 2 + len(function_bytes)] = function_bytes
    data_section_raw_size = align_up(len(content), file_alignment)
    data_section = bytes(content).ljust(data_section_raw_size, b'\x00')
    code_section_va = align_up(data_section_va + max(len(content), data_section_raw_size), section_alignment)
    code_rva = code_section_va
    old_entrypoint = pe.OPTIONAL_HEADER.AddressOfEntryPoint
    if not old_entrypoint:
        raise ValueError('The source PE has no entry point')
    code = bytearray()
    code.extend(b'`\xe8\x00\x00\x00\x00[\x81\xeb')
    code.extend(struct.pack('<I', code_rva + 6))
    code.extend(b'\x8d\x83')
    code.extend(struct.pack('<I', iat_rva))
    code.extend(b'\xff\x10a\xe9')
    code.extend(struct.pack('<i', old_entrypoint - (code_rva + 27)))
    code_raw_size = align_up(len(code), file_alignment)
    code_section = bytes(code).ljust(code_raw_size, b'\x00')
    data_section_header = struct.pack('<8sIIIIIIHHI', b'.nat\x00\x00\x00\x00', len(content), data_section_va, data_section_raw_size, data_section_raw_pointer, 0, 0, 0, 0, 3221225536)
    code_section_raw_pointer = data_section_raw_pointer + data_section_raw_size
    code_section_header = struct.pack('<8sIIIIIIHHI', b'.ntc\x00\x00\x00\x00', len(code), code_section_va, code_raw_size, code_section_raw_pointer, 0, 0, 0, 0, 1610612768)
    first_header_offset = pe.sections[-1].get_file_offset() + 40
    if first_header_offset + 80 > pe.OPTIONAL_HEADER.SizeOfHeaders:
        raise ValueError('The executable has no free PE section-header slots')
    patched = bytearray(pe_prefix)
    patched[first_header_offset:first_header_offset + 40] = data_section_header
    patched[first_header_offset + 40:first_header_offset + 80] = code_section_header
    if data_section_raw_pointer > len(patched):
        patched.extend(b'\x00' * (data_section_raw_pointer - len(patched)))
    patched.extend(data_section)
    patched.extend(code_section)
    file_header_offset = pe.FILE_HEADER.get_file_offset()
    struct.pack_into('<H', patched, file_header_offset + 2, len(pe.sections) + 2)
    optional_header_offset = pe.OPTIONAL_HEADER.get_file_offset()
    struct.pack_into('<I', patched, optional_header_offset + 4, pe.OPTIONAL_HEADER.SizeOfCode + code_raw_size)
    struct.pack_into('<I', patched, optional_header_offset + 8, pe.OPTIONAL_HEADER.SizeOfInitializedData + data_section_raw_size)
    struct.pack_into('<I', patched, optional_header_offset + 16, code_rva)
    image_size = align_up(code_section_va + max(len(code), code_raw_size), section_alignment)
    struct.pack_into('<I', patched, optional_header_offset + 56, image_size)
    import_directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']]
    struct.pack_into('<II', patched, import_directory.get_file_offset(), data_section_va, descriptor_bytes)
    struct.pack_into('<I', patched, optional_header_offset + 64, 0)
    check = pefile.PE(data=bytes(patched), fast_load=False)
    imported = [entry.dll.decode('ascii', 'replace') for entry in check.DIRECTORY_ENTRY_IMPORT]
    if dll_name not in imported:
        raise ValueError('The PE import table did not retain the injected helper')
    if len(check.sections) != len(pe.sections) + 2:
        raise ValueError('The injected PE section did not parse')
    if check.OPTIONAL_HEADER.AddressOfEntryPoint != code_rva:
        raise ValueError('The PE entry point does not target the initialization stub')
    return (bytes(patched), {'sections': ['.nat', '.ntc'], 'data_section_rva': f'0x{data_section_va:X}', 'data_section_raw_pointer': f'0x{data_section_raw_pointer:X}', 'data_section_raw_size': data_section_raw_size, 'code_section_rva': f'0x{code_section_va:X}', 'code_section_raw_pointer': f'0x{code_section_raw_pointer:X}', 'code_section_raw_size': code_raw_size, 'import_directory_rva': f'0x{data_section_va:X}', 'import_descriptors': descriptor_count - 1, 'hook_dll': dll_name, 'hook_export': function_name, 'initialization': 'position-independent entry stub calls the helper after DLL initialization and before the original entry point', 'machine': 'x86'})

def rewrite_story_lsb(source_lsb: bytes, prepared: list[dict], pua_map: dict[str, str]) -> tuple[bytes, dict]:
    script = LMScript.from_lsb(source_lsb, call_name=SOURCE_STORY)
    if script.version != 117:
        raise ValueError(f'Unexpected LMScript version {script.version}')
    original_lines = [(type(command).__name__, command.LineNo) for command in script.commands]
    text_commands = {command.LineNo: command for command in script.commands if type(command).__name__ == 'TextIns'}
    patches_by_command: dict[int, list[tuple[int, int, list, dict]]] = collections.defaultdict(list)
    for row in prepared:
        if row['kind'] != 'segment':
            continue
        source_file, command_line, page_index = row['source']
        if source_file != SOURCE_STORY or command_line not in text_commands:
            raise ValueError(f"Unsupported dialogue selector {row['source']}")
        body = text_commands[command_line].args['Text']
        start = int(row['glyph_start'])
        end = int(row['glyph_end'])
        if start < 0 or end < start or end >= len(body.body):
            raise ValueError(f"Invalid glyph range at {row['source']}: {start}-{end}")
        original_slice = body.body[start:end + 1]
        original_characters = [glyph for glyph in original_slice if isinstance(glyph, TWdChar)]
        line_breaks = [glyph for glyph in original_slice if isinstance(glyph, TWdOpeReturn) and int(glyph.break_type) == 0]
        if not original_characters or not line_breaks:
            raise ValueError(f"Dialogue range lacks text or its trailing line break at {row['source']}")
        character_template = original_characters[0]
        line_template = line_breaks[-1]
        replacement = []
        inserted = False
        for glyph in original_slice:
            if isinstance(glyph, TWdChar):
                if not inserted:
                    for line_index, line in enumerate(row['wrapped_lines']):
                        if line_index:
                            replacement.append(copy(line_template))
                        for character in line:
                            new_glyph = copy(character_template)
                            new_glyph.ch = character
                            new_glyph.decorator = 0
                            replacement.append(new_glyph)
                    inserted = True
            elif isinstance(glyph, TWdOpeReturn) and int(glyph.break_type) == 0:
                if glyph is line_template:
                    replacement.append(glyph)
            else:
                replacement.append(glyph)
        if not inserted:
            raise ValueError(f"Could not place translated text at {row['source']}")
        patches_by_command[command_line].append((start, end, replacement, row))
    for command_line, patches in patches_by_command.items():
        body = text_commands[command_line].args['Text']
        ordered = sorted(patches, key=lambda patch: patch[0], reverse=True)
        previous_start = len(body.body)
        for start, end, replacement, row in ordered:
            if end >= previous_start:
                raise ValueError(f'Overlapping glyph ranges in TextIns {command_line}')
            body.body[start:end + 1] = replacement
            previous_start = start
    choice_rows = [row for row in prepared if row['kind'] == 'choice']
    choice_by_source = {normalize_source(row['text']): row for row in choice_rows}
    choice_pairs = []
    choice_selectors = []
    for identifier, choice in script.get_menu_choices():
        row = choice_by_source.get(normalize_source(choice.text))
        if row is None:
            raise ValueError(f'No extracted choice row matches {choice.text!r}')
        choice_pairs.append((identifier, map_text(row['target_text'], pua_map)))
        choice_selectors.append({'source': choice.text, 'target': row['target_text'], 'selector': f'{SOURCE_STORY}:menu line {identifier.line_no} choice {identifier.choice_index}'})
    if len(choice_pairs) != len(choice_rows):
        raise ValueError(f'Choice coverage mismatch: {len(choice_pairs)} runtime choices vs {len(choice_rows)} extracted rows')
    translated_count, failed_count = script.replace_menu_choices(choice_pairs)
    if translated_count != len(choice_pairs) or failed_count:
        raise ValueError(f'Menu replacement failed: translated={translated_count}, failed={failed_count}')
    output = script.to_lsb()
    check = LMScript.from_lsb(output, call_name=SOURCE_STORY)
    if check.to_lsb() != output:
        raise ValueError('The rewritten LSB is not byte-stable after parsing')
    if [(type(command).__name__, command.LineNo) for command in check.commands] != original_lines:
        raise ValueError('The command list changed while writing translated text')
    source_text_commands = {command.LineNo: command for command in check.commands if type(command).__name__ == 'TextIns'}
    source_counts = collections.Counter()
    output_counts = collections.Counter()
    for command in script.commands:
        if type(command).__name__ == 'TextIns':
            for glyph in command.args['Text'].body:
                if isinstance(glyph, TWdOpeEvent):
                    source_counts[glyph.event.split('\r\n')[0].lstrip('\x01')] += 1
                elif isinstance(glyph, TWdOpeReturn):
                    source_counts[f'return:{int(glyph.break_type)}'] += 1
    for command in check.commands:
        if type(command).__name__ == 'TextIns':
            for glyph in command.args['Text'].body:
                if isinstance(glyph, TWdOpeEvent):
                    output_counts[glyph.event.split('\r\n')[0].lstrip('\x01')] += 1
                elif isinstance(glyph, TWdOpeReturn):
                    output_counts[f'return:{int(glyph.break_type)}'] += 1
    for event in ('PAUSE', 'NAMELABEL', 'WAIT', 'MESON', 'MESOFF', 'PLAYSND', 'CHANGECG'):
        if source_counts[event] != output_counts[event]:
            raise ValueError(f'The {event} control count changed: {source_counts[event]} -> {output_counts[event]}')
    if source_counts['return:1'] != output_counts['return:1']:
        raise ValueError('Original page boundaries changed')
    return (output, {'script_version': check.version, 'command_count': len(check.commands), 'textins_count': len(source_text_commands), 'choice_count': translated_count, 'source_controls': dict(source_counts), 'output_controls': dict(output_counts), 'choice_selectors': choice_selectors, 'bytes': len(output), 'sha256': sha256_bytes(output)})

def write_ledger(path: Path, prepared: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ['record_id', 'source_member', 'source_selector', 'source_text', 'target_text', 'context', 'translation_source', 'control_audit', 'status']
    written = 0
    with path.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in prepared:
            if row['kind'] not in ('segment', 'choice'):
                continue
            source = row['source']
            if row['kind'] == 'segment':
                _, command_line, page_index = source
                selector = f"{SOURCE_STORY}:TextIns {command_line} page {page_index} glyphs {row['glyph_start']}-{row['glyph_end']}"
                context = f"dialogue; visual nameplate {row['runs'][0][0] or 'none'} remains image-backed"
                controls = 'Original PAUSE/PAGE, NAMELABEL, history variable, audio and timing events retained; English/Japanese line wraps remeasured in GDI and reflowed inside the same segment.'
            else:
                selector = f'{SOURCE_STORY}:choice {source[1]}'
                context = 'choice'
                controls = 'Selection identity, branch target and menu order retained; CP932 PUA glyph aliases applied only to unencodable Chinese characters.'
            writer.writerow({'record_id': f"{SOURCE_STORY}:{row['translation_id']}", 'source_member': SOURCE_STORY, 'source_selector': selector, 'source_text': row['text'], 'target_text': row['target_text'], 'context': context, 'translation_source': f"SQLite artificialtrans.machineTrans.rengong row {row['translation_id']}", 'control_audit': controls, 'status': 'translated; statically verified'})
            written += 1
    return written

def main() -> None:
    parser = argparse.ArgumentParser(description='Build the native PC patch for [PC-JP]ナタリア.')
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--sqlite', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path, required=True)
    parser.add_argument('--font', type=Path, default=FONT_SOURCE_DEFAULT)
    parser.add_argument('--hook-dll', type=Path, required=True)
    parser.add_argument('--font-license', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    source_exe = args.exe.resolve()
    sqlite_path = args.sqlite.resolve()
    audit_dir = args.audit_dir.resolve()
    output_dir = args.output_dir.resolve()
    live_dll_path = source_exe.parent / 'live.dll'
    if not source_exe.is_file() or not sqlite_path.is_file() or (not args.hook_dll.is_file()):
        raise FileNotFoundError('The source EXE, title SQLite DB and compiled hook DLL are required')
    if not live_dll_path.is_file():
        raise FileNotFoundError(f'The original LiveMaker runtime DLL is missing: {live_dll_path}')
    source_hash = sha256_file(source_exe)
    if source_hash != EXPECTED_SOURCE_SHA256:
        raise ValueError(f'Source MyGame.exe hash mismatch: {source_hash}')
    raw_rows = read_audit_rows(audit_dir)
    by_source, translated_db_rows = read_translation_db(sqlite_path)
    prepared, coverage = build_translations(raw_rows, by_source)
    segment_rows = [row for row in prepared if row['kind'] == 'segment']
    choice_rows = [row for row in prepared if row['kind'] == 'choice']
    merged_rows = [row for row in prepared if row['kind'] == 'merged']
    if coverage.get('segment') != 3158 or coverage.get('choice') != 4 or coverage.get('merged') != 815:
        raise ValueError(f'Unexpected extraction/translation coverage: {coverage}')
    pua_map = make_pua_map(prepared)
    output_dir.mkdir(parents=True, exist_ok=True)
    font_path = output_dir / FONT_FILENAME
    font_report = create_local_font(args.font.resolve(), font_path, pua_map)
    display_chars = {map_text(row['target_text'], pua_map)[index] for row in prepared if row['kind'] in ('segment', 'choice') for index in range(len(map_text(row['target_text'], pua_map)))}
    widths = measure_gdi(font_path, display_chars)
    segments_by_page, layout_report = collect_layout(prepared, pua_map, widths)
    hook_path = output_dir / HOOK_DLL_NAME
    shutil.copy2(args.hook_dll.resolve(), hook_path)
    hook_report = {'file': hook_path.name, 'bytes': hook_path.stat().st_size, 'sha256': sha256_file(hook_path)}
    license_path = output_dir / 'LXGW-WenKai-OFL.txt'
    shutil.copy2(args.font_license.resolve(), license_path)
    source_archive = LMArchive(name=str(source_exe), mode='r')
    archive_version = source_archive.version
    archive_members = source_archive.infolist()
    original_story = source_archive.read(SOURCE_STORY, skip_checksum=False)
    source_story_script = LMScript.from_lsb(original_story, call_name=SOURCE_STORY)
    if source_story_script.to_lsb() != original_story:
        raise ValueError('The source story script is not byte-stable under the selected parser')
    translated_lsb, script_report = rewrite_story_lsb(original_story, prepared, pua_map)
    stub = source_archive.read_exe()
    stub_path = output_dir / 'MyGame_PE_stub.exe'
    patched_stub, pe_report = inject_static_import(stub, HOOK_DLL_NAME, 'NataliaTextHookInitialize')
    stub_path.write_bytes(patched_stub)
    patched_exe = output_dir / 'MyGame_zhCN_v0.1.0.exe'
    archive_writer = LMArchive(name=str(patched_exe), mode='w', exe=str(stub_path), version=archive_version)
    changed_members = []
    try:
        for info in archive_members:
            compressed = source_archive.read(info, decompress=False, skip_checksum=False)
            if info.name == SOURCE_STORY:
                if int(info.compress_type) == 0:
                    compressed = zlib.compress(translated_lsb)
                elif int(info.compress_type) == 1:
                    compressed = translated_lsb
                else:
                    raise ValueError(f'Unsupported story compression type {info.compress_type}')
                archive_writer.writebytes(info, compressed, skip_checksum=False)
                changed_members.append(info.name)
            else:
                archive_writer.writebytes(info, compressed, skip_checksum=True)
        archive_writer.close()
    except Exception:
        archive_writer.close()
        source_archive.close()
        raise
    if changed_members != [SOURCE_STORY]:
        source_archive.close()
        raise ValueError(f'Unexpected modified archive members: {changed_members}')
    readback = LMArchive(name=str(patched_exe), mode='r')
    if readback.version != archive_version or len(readback.infolist()) != len(archive_members):
        raise ValueError('The rebuilt VF archive identity changed')
    unchanged = 0
    for old_info in archive_members:
        new_info = readback.getinfo(old_info.name)
        if old_info.name == SOURCE_STORY:
            continue
        old_raw = source_archive.read(old_info, decompress=False, skip_checksum=True)
        new_raw = readback.read(new_info, decompress=False, skip_checksum=True)
        if old_raw != new_raw:
            raise ValueError(f'Unchanged LiveMaker member differs: {old_info.name}')
        unchanged += 1
    if readback.read(SOURCE_STORY, skip_checksum=False) != translated_lsb:
        raise ValueError('The packaged story LSB does not match the generated script')
    if readback.read_exe() != patched_stub:
        raise ValueError('The rebuilt executable prefix does not match the import patch')
    import_check = pefile.PE(data=patched_stub, fast_load=False)
    hook_imports = [entry.dll.decode('ascii', 'replace') for entry in import_check.DIRECTORY_ENTRY_IMPORT if entry.dll.decode('ascii', 'replace').lower() == HOOK_DLL_NAME.lower()]
    if len(hook_imports) != 1:
        raise ValueError('The patched executable does not load exactly one native text hook')
    ledger_path = output_dir / 'translation_ledger.csv'
    ledger_count = write_ledger(ledger_path, prepared)
    pua_path = output_dir / 'cp932_pua_map.json'
    pua_path.write_text(json.dumps({key: f'U+{ord(value):04X}' for key, value in pua_map.items()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    layout_path = output_dir / 'layout_audit.json'
    layout_path.write_text(json.dumps(layout_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    audit = {'title': TITLE, 'source_platform': 'PC-JP', 'target_platform': 'native Windows PC', 'native_patch_format': 'LiveMaker VF/LMScript rebuild plus x86 PE import hook; distributed as a source-hash-bound delta', 'source_exe': {'file': source_exe.name, 'bytes': source_exe.stat().st_size, 'sha256': source_hash}, 'live_dll': {'file': 'live.dll', 'bytes': live_dll_path.stat().st_size, 'sha256': sha256_file(live_dll_path)}, 'translation_database': {'file': sqlite_path.name, 'rows': translated_db_rows, 'table': 'artificialtrans.machineTrans.rengong'}, 'coverage': {'segments': len(segment_rows), 'choices': len(choice_rows), 'merged_audit_rows': len(merged_rows), 'rows_in_ledger': ledger_count}, 'source_archive': {'vf_version': archive_version, 'members': len(archive_members), 'changed_members': changed_members, 'unchanged_members_byte_identical': unchanged}, 'translated_story': script_report, 'font': font_report, 'hook': hook_report, 'pe_import_patch': pe_report, 'layout': layout_report, 'pua_mapping': {'count': len(pua_map), 'start': f'U+{FONT_PUA_START:04X}' if pua_map else None, 'end': f'U+{FONT_PUA_START + len(pua_map) - 1:04X}' if pua_map else None}, 'runtime_tested': False, 'image_text_policy': 'Image-contained title/menu/nameplate text and image assets were not OCRed or edited.', 'known_limitations': ['Static nameplate labels remain Japanese image assets; the skill excludes image-contained text by default.', 'Image-based title/menu labels and the empty replay-name table are unchanged.', 'No original game executable was launched; runtime_tested is false.']}
    audit_path = output_dir / 'build_audit.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    source_archive.close()
    readback.close()
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
