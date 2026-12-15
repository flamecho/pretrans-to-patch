"""Build a reversible Atmosphere LayeredFS patch for Tsukikage no Kusari."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import sqlite3
import struct
import sys
import zipfile
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from tsukikage_native_book import NATIVE_BOOK_TEXT, native_book_category
ROOT = Path(__file__).resolve().parents[1]
EXTRACTOR_CANDIDATES = (ROOT / 'dist/pretrans-extractor-v1.6.0/scripts', ROOT / '_tmp_kure_pretrans_fix_20261126/pretrans-extractor/scripts')
EXTRACTOR = next((path for path in EXTRACTOR_CANDIDATES if (path / '_lib/himehibi_disasm.py').is_file()), EXTRACTOR_CANDIDATES[0])
sys.path.insert(0, str(EXTRACTOR))
from _lib.himehibi_disasm import disasm
from _lib.himehibi_lsdarc import read_index
TITLE_ID = '0100f7401aa74000'
BUILD_ID = '56b8210fec1eea5e667c027fc6ee81aebb75ae3f000000000000000000000000'
TITLE_NAME = '月影の鎖 -錯乱パラノイア-'
PACKAGE_NAME = '月影の鎖_简体中文剧情补丁'
BASE_VERSION = '1.0.0 (XCI has no matching update CNMT)'
SOURCE_XCI_SHA256 = 'B82BC7CC992AFE846A15EA5E4E34DE186D288AB25EC37AACDD8769467C53FF15'
EXCLUDED_CONTENT = ['画像に焼き込まれた文字', 'CERO_VITA (excluded Vita script copy)', 'developer-only DEBUG menu']
EXPECTED_TRANSLATION_COUNTS = {'dialogue_segment': 31806, 'title': 313, 'option': 396, 'speaker_labels': 88, 'default_names': 6}
NATIVE_CODE_SIZE = 690272
README_TEXT = None
NATIVE_CODE_PATCHES = {139136: bytes.fromhex('03 c0 a0 e3')}
NATIVE_CODE_PATCH_ORIGINALS = {139136: bytes.fromhex('00 c0 a0 e3')}
WRAP_WIDTH = 22.0
FONT_PATH = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONT_RENDER_SIZE = 38
FONT_HORIZONTAL_SHIFT = 0
FONT_SUPERSAMPLE = 8
DIALOGUE_LINE_SPACING_ADD = 3
NATIVE_BYTE_TOKEN_BASE = 983040
WIDTH = HEIGHT = 38
CELL_COLUMNS = 112
CELL_ROWS = 64
GLYPH_COUNT = CELL_COLUMNS * CELL_ROWS
SOURCE_NAME_DEFAULTS = {'1802': '冬浦', '0c02': 'めぐみ'}
NAME_DEFAULTS = {'1802': '冬浦', '0c02': '惠'}
SKIP_SCENARIO = {'AUTOEXEC', 'DEBUG', 'INIT', 'RELOAD', 'SELECT2', 'CERO_VITA', 'PRG_BG', 'PRG_EFFECT', 'PRG_NAME', 'PRG_PLATE', 'PRG_ROUTE', 'PRG_STAND'}
RE_RUBY = re.compile('#r([^|#]*)\\|[^#]*#')
RE_CONTROL = re.compile('\\\\[A-Za-z]')
RE_EMPHASIS = re.compile('@r(.*?)@0', re.S)
RE_GLOSSARY_EMPHASIS = re.compile('@r(.*?)@0', re.S)
RE_TRAILING_CONTROL = re.compile('(?:\\\\[ud])+$')
CLOSE_PUNCTUATION = set('，。！？、；：」』）》】〕〉）］｝…,.!?;:)]}％')
OPEN_PUNCTUATION = set('「『（《【〔〈［｛({[')
GLOSSARY_HIGHLIGHT_ALIASES = _ptp_config.value('glossary_highlight_aliases_ec90322003')
GLOSSARY_TEXT_REPLACEMENTS = _ptp_config.value('glossary_text_replacements_e129a9b4f0')
PROMPTS = _ptp_config.value('text_mapping_819f51e8b8')
NATIVE_EXTRA_TEXT = _ptp_config.value('text_mapping_12a1690402')
SPEAKER_LABELS = _ptp_config.value('speaker_labels_97936291af')

def sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()

def normalize(text: str) -> str:
    return re.sub('\\s+', '', text)

def load_translations(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        member = next((name for name in archive.namelist() if name.endswith('.sqlite')))
        connection = sqlite3.connect(':memory:')
        connection.deserialize(archive.read(member))
    translations: dict[str, str] = {}
    for source, machine in connection.execute('SELECT source, machineTrans FROM artificialtrans WHERE source IS NOT NULL'):
        target = json.loads(machine or '{}').get('rengong')
        if not isinstance(target, str) or not target.strip():
            continue
        key = normalize(source)
        if key in translations:
            assert translations[key] == target, (source, target, translations[key])
        translations[key] = target
    connection.close()
    return translations

def load_scripts(work: Path):
    entries, _ = read_index(work / 'romfs/SCRDATA.BIN')
    archive = (work / 'romfs/SCRDATA.ARC').read_bytes()
    scripts = {}
    for entry in entries:
        raw = archive[entry['off']:entry['off'] + entry['usz']]
        assert len(raw) == entry['usz'] and (not entry['isp'])
        instructions, error = disasm(raw)
        assert error is None and raw.startswith(b'SCR 2.00'), (entry['name'], error)
        scripts[entry['name'].upper()] = (entry, raw, instructions)
    return (entries, scripts)

def parse_operand_bytes(raw: bytes, offset: int, size: int):
    values = []
    cursor = offset + 5
    end = offset + size
    while cursor < end:
        kind = raw[cursor]
        cursor += 1
        if kind == 3:
            stop = raw.index(0, cursor, end)
            values.append((kind, raw[cursor:stop]))
            cursor = stop + 1
        else:
            length = {0: 1, 1: 4, 2: 2, 4: 2, 5: 4, 6: 2, 7: 2, 8: 2}[kind]
            values.append((kind, raw[cursor:cursor + length]))
            cursor += length
    assert cursor == end
    return values

def visible_source(segment: str, slots: dict[str, str], slot_refs: list[str]):
    segment = RE_RUBY.sub('\\1', segment)
    segment = RE_EMPHASIS.sub('\\1', segment)
    segment = segment.replace('@r', '').replace('#@0', '').replace('@0', '')
    output = []
    spans: list[tuple[int, int, str]] = []
    cursor = 0
    while cursor < len(segment):
        if segment.startswith('#r', cursor):
            bar = segment.find('|', cursor + 2)
            stop = segment.find('#', bar + 1) if bar >= 0 else -1
            if bar >= 0 and stop >= 0:
                output.append(segment[cursor + 2:bar])
                cursor = stop + 1
                continue
        if segment.startswith('@r', cursor):
            stop = segment.find('@0', cursor + 2)
            if stop >= 0:
                output.append(segment[cursor + 2:stop])
                cursor = stop + 2
                continue
        if segment.startswith('%s', cursor):
            slot = slot_refs.pop(0) if slot_refs else ''
            value = slots.get(slot, '')
            start = sum(map(len, output))
            output.append(value)
            spans.append((start, start + len(value), slot))
            cursor += 2
            continue
        if segment.startswith('\\', cursor) and cursor + 1 < len(segment):
            cursor += 2
            continue
        if segment.startswith('@', cursor) and cursor + 1 < len(segment) and segment[cursor + 1].isalpha():
            cursor += 2
            continue
        output.append(segment[cursor])
        cursor += 1
    text = ''.join(output)
    spans.sort()
    return (text, spans)

def glossary_unlocks_by_segment(instructions):
    unlocks = defaultdict(list)
    pending_ids = []
    current_term_id = None
    for offset, opcode, _, ident, operands in instructions:
        if opcode == 37 and len(operands) == 2 and (operands[0] == (2, '8804')) and (operands[1][0] == 1):
            current_term_id = int.from_bytes(bytes.fromhex(operands[1][1]), 'little')
        elif opcode == 245 and operands == [(3, 'TERM_OPEN')]:
            assert current_term_id is not None, (ident, 'TERM_OPEN without glossary id')
            pending_ids.append(current_term_id)
            current_term_id = None
        elif opcode in (90, 252) and operands and (operands[0][0] == 3):
            original = operands[0][1]
            marks = list(RE_GLOSSARY_EMPHASIS.finditer(original))
            assert len(marks) == len(pending_ids), (ident, pending_ids, original, marks)
            assert all((0 <= term_id < 92 for term_id in pending_ids)), (ident, pending_ids)
            term_cursor = 0
            for segment_index, segment in enumerate(original.split('\\c')):
                segment_marks = list(RE_GLOSSARY_EMPHASIS.finditer(segment))
                count = len(segment_marks)
                if count:
                    unlocks[offset, segment_index] = pending_ids[term_cursor:term_cursor + count]
                    term_cursor += count
            assert term_cursor == len(pending_ids), (ident, pending_ids, original)
            pending_ids.clear()
    assert not pending_ids, pending_ids
    return unlocks

def glossary_entry_titles():
    entries = [target for offset, target in NATIVE_BOOK_TEXT.items() if native_book_category(offset) == 'dictionary_entry']
    assert len(entries) == 92
    titles = []
    for entry in entries:
        match = re.match('『([^』]+)』', entry)
        titles.append(match.group(1) if match else '')
    return titles

def glossary_term_translations(native: bytes):
    return {native[offset:native.index(0, offset)].decode('utf-8'): target for offset, target in NATIVE_BOOK_TEXT.items() if native_book_category(offset) == 'dictionary_term'}

def display_width(text: str) -> float:
    width = 0.0
    cursor = 0
    while cursor < len(text):
        if text.startswith('%s', cursor):
            width += 2.0
            cursor += 2
        else:
            width += 0.5 if text[cursor].isascii() else 1.0
            cursor += 1
    return width

def visible_glossary_token(token: str) -> str:
    if token.startswith('@r') and token.endswith('@0'):
        return token[2:-2]
    return token

def add_glossary_highlights(source: str, target: str, term_ids: list[int], titles: list[str], term_translations: dict[str, str], script: str, ident: int, events: list[dict]):
    marks = list(RE_GLOSSARY_EMPHASIS.finditer(source))
    assert len(marks) == len(term_ids), (script, ident, term_ids, source)
    if not marks:
        return target
    spans = []
    for mark, term_id in zip(marks, term_ids, strict=True):
        source_term = RE_RUBY.sub('\\1', mark.group(1))
        for original, replacement in GLOSSARY_TEXT_REPLACEMENTS.get(term_id, ()):
            if original in target:
                target = target.replace(original, replacement, 1)
        candidates = list(dict.fromkeys(filter(None, (titles[term_id], term_translations.get(source_term), *GLOSSARY_HIGHLIGHT_ALIASES.get(term_id, ()), source_term))))
        expected = len(target) * mark.start() / max(1, len(source))
        matches = []
        for candidate in candidates:
            search = 0
            while True:
                start = target.find(candidate, search)
                if start < 0:
                    break
                matches.append((abs(start - expected), -len(candidate), start, start + len(candidate), candidate))
                search = start + 1
        assert matches, (script, ident, term_id, source_term, target, candidates)
        _, _, start, end, phrase = min(matches)
        assert not any((start < other_end and other_start < end for other_start, other_end, *_ in spans)), (script, ident, phrase, spans)
        spans.append((start, end, phrase, term_id, source_term))
    for start, end, phrase, term_id, source_term in sorted(spans, reverse=True):
        target = target[:start] + '@r' + target[start:end] + '@0' + target[end:]
        events.append({'script': script, 'id': ident, 'kind': 'dictionary_highlight', 'dictionary_entry_id': term_id, 'source': source_term, 'translation': phrase})
    return target

def name_candidates(slot: str):
    if slot == '1802':
        return ('冬浦',)
    if slot == '0c02':
        return ('小惠', '惠')
    return ()

def restore_dynamic_names(source: str, target: str, spans):
    claims = []
    used: list[tuple[int, int]] = []
    for source_start, _, slot in spans:
        candidates = []
        expected = len(target) * source_start / max(1, len(source))
        for value in name_candidates(slot):
            for match in re.finditer(re.escape(value), target):
                span = (match.start(), match.end())
                if any((start < span[1] and span[0] < end for start, end in used)):
                    continue
                if value == '惠':
                    before = target[match.start() - 1:match.start()]
                    after = target[match.end():match.end() + 1]
                    if before in {'优', '恩'} or after in {'利', '及', '顾'}:
                        continue
                length_penalty = 0 if value != '惠' else 1
                candidates.append((abs(match.start() - expected) + length_penalty, match.start(), match.end()))
        if candidates:
            _, start, end = min(candidates)
            used.append((start, end))
            replacement = '小%s' if slot == '0c02' and target[start:end] == '小惠' else '%s'
            claims.append((start, end, slot, replacement))
    for start, end, slot, replacement in sorted(claims, reverse=True):
        target = target[:start] + replacement + target[end:]
    return (target, claims)

def preserve_source_quote_boundaries(source: str, target: str) -> str:
    opening_quote = '「'
    closing_quote = '」'
    missing_opening = max(0, source.count(opening_quote) - target.count(opening_quote))
    missing_closing = max(0, source.count(closing_quote) - target.count(closing_quote))
    leading = len(target) - len(target.lstrip(' \u3000'))
    trailing = len(target.rstrip(' \u3000'))
    if missing_opening:
        target = target[:leading] + opening_quote * missing_opening + target[leading:]
    trailing = len(target.rstrip(' \u3000'))
    if missing_closing:
        target = target[:trailing] + closing_quote * missing_closing + target[trailing:]
    assert target.count(opening_quote) >= source.count(opening_quote)
    assert target.count(closing_quote) >= source.count(closing_quote)
    return target

def wrap_text(text: str, width: float | None=None) -> str:
    if width is None:
        width = WRAP_WIDTH
    tokens = []
    cursor = 0
    while cursor < len(text):
        if text.startswith('%s', cursor):
            tokens.append(('%s', 2.0))
            cursor += 2
            continue
        if text.startswith('@r', cursor):
            stop = text.find('@0', cursor + 2)
            assert stop >= 0, text
            token = text[cursor:stop + 2]
            tokens.append((token, display_width(token[2:-2])))
            cursor = stop + 2
            continue
        char = text[cursor]
        tokens.append((char, 0.5 if char.isascii() else 1.0))
        cursor += 1
    lines = []
    current = []
    used = 0.0
    for index, (token, advance) in enumerate(tokens):
        if current and used + advance > width:
            visible_token = visible_glossary_token(token)
            previous_visible = visible_glossary_token(current[-1][0])
            if visible_token in CLOSE_PUNCTUATION and len(current) > 1:
                previous, previous_advance = current.pop()
                lines.append(''.join((part for part, _ in current)))
                current = [(previous, previous_advance), (token, advance)]
                used = previous_advance + advance
            elif previous_visible in OPEN_PUNCTUATION:
                previous, previous_advance = current.pop()
                lines.append(''.join((part for part, _ in current)))
                current = [(previous, previous_advance), (token, advance)]
                used = previous_advance + advance
            else:
                lines.append(''.join((part for part, _ in current)))
                current = [(token, advance)]
                used = advance
        else:
            current.append((token, advance))
            used += advance
    if current:
        lines.append(''.join((part for part, _ in current)))
    assert ''.join(lines) == text
    return '\\n'.join(lines)

def read_unicode_table(raw: bytes):
    fields = raw.split(b'\x00')
    assert fields[-1] == b'' and len(fields) % 2 == 1
    rows = []
    for char, code in zip(fields[:-1:2], fields[1:-1:2], strict=True):
        text = char.decode('utf-8')
        assert len(text) == 1 and len(code) in (1, 2)
        rows.append((text, code))
    return rows

def glyph_mapping(native: bytes):
    signature = struct.pack('<HHH', 33088, 33150, 256)
    starts = [match.start() for match in re.finditer(re.escape(signature), native)]
    assert len(starts) == 1, [hex(offset) for offset in starts]
    range_start = starts[0]
    ranges = [struct.unpack_from('<HHH', native, range_start + index * 6) for index in range(23)]
    assert ranges[0] == (33088, 33150, 256)
    assert ranges[19] == (34975, 35068, 811)
    extended = []
    cursor = range_start + 24 * 6
    while cursor + 2 <= len(native):
        value, = struct.unpack_from('<H', native, cursor)
        if not value:
            break
        extended.append(value)
        cursor += 2
    assert len(extended) == 3390 and extended[0] == 39071 and (len(set(extended)) == len(extended))
    later = {code: 3776 + index for index, code in enumerate(extended)}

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
        for first, last, offset in ranges[:20]:
            if first <= code <= last:
                return code - first + offset
        return None
    return (ranges, extended, index)

def native_utf8_strings(native: bytes):
    result = {}
    start = 692224
    stop = 876544
    cursor = start
    while cursor < stop:
        terminator = native.find(b'\x00', cursor, stop)
        if terminator < 0:
            break
        raw = native[cursor:terminator]
        if not 1 < len(raw) <= 4096:
            cursor = terminator + 1
            continue
        text = decode_native_bytes(raw)
        raw_controls = [index for index, char in enumerate(text) if NATIVE_BYTE_TOKEN_BASE <= ord(char) <= NATIVE_BYTE_TOKEN_BASE + 255]
        visible_positions = [index for index, char in enumerate(text) if ord(char) >= 32 and (not NATIVE_BYTE_TOKEN_BASE <= ord(char) <= NATIVE_BYTE_TOKEN_BASE + 255)]
        if raw_controls and visible_positions and (max(raw_controls) >= min(visible_positions)):
            cursor = terminator + 1
            continue
        if any(('\u3040' <= char <= 'ヿ' or '㐀' <= char <= '鿿' for char in text)):
            result[cursor] = text
        cursor = terminator + 1
    return result

def decode_native_bytes(raw: bytes):
    output = []
    cursor = 0
    while cursor < len(raw):
        try:
            output.append(raw[cursor:].decode('utf-8'))
            break
        except UnicodeDecodeError as error:
            valid_end = cursor + error.start
            if valid_end > cursor:
                output.append(raw[cursor:valid_end].decode('utf-8'))
            output.extend((chr(NATIVE_BYTE_TOKEN_BASE + value) for value in raw[valid_end:cursor + error.end]))
            cursor += error.end
    return ''.join(output)

def encode_native_bytes(text: str, aliases: dict[str, bytes]):
    output = bytearray()
    for char in text:
        codepoint = ord(char)
        if NATIVE_BYTE_TOKEN_BASE <= codepoint <= NATIVE_BYTE_TOKEN_BASE + 255:
            output.append(codepoint - NATIVE_BYTE_TOKEN_BASE)
        elif char in aliases:
            output.extend(aliases[char])
        else:
            output.extend(char.encode('utf-8'))
    return bytes(output)

def native_control_signature(text: str):
    return [ord(char) if ord(char) < 32 else ord(char) - NATIVE_BYTE_TOKEN_BASE for char in text if ord(char) < 32 or NATIVE_BYTE_TOKEN_BASE <= ord(char) <= NATIVE_BYTE_TOKEN_BASE + 255]

def native_line_indents(text: str):
    indents = []
    for line in text.split('\n'):
        cursor = 0
        while cursor < len(line) and (ord(line[cursor]) < 32 or NATIVE_BYTE_TOKEN_BASE <= ord(line[cursor]) <= NATIVE_BYTE_TOKEN_BASE + 255):
            cursor += 1
        remainder = line[cursor:]
        indents.append(remainder[:len(remainder) - len(remainder.lstrip(' \t\u3000'))])
    return indents

def speaker_target(value: str):
    left = len(value) - len(value.lstrip(' \u3000'))
    right = len(value.rstrip(' \u3000'))
    core = value[left:right]
    assert core in SPEAKER_LABELS, repr(core)
    return value[:left] + SPEAKER_LABELS[core] + value[right:]

def prepare_translations(work: Path, database: Path, extra_translations=None, skip_scenario=None, strict=True):
    translations = load_translations(database)
    extra_translations = extra_translations or {}
    skipped_scripts = set(SKIP_SCENARIO if skip_scenario is None else skip_scenario)
    entries, scripts = load_scripts(work)
    native = (work / 'main.flat').read_bytes()
    dictionary_titles = glossary_entry_titles()
    dictionary_terms = glossary_term_translations(native)
    source_glyph_text = set()
    script_targets = defaultdict(dict)
    translations_found = Counter()
    events = []
    speaker_occurrences = Counter()
    for name, (_, raw, instructions) in scripts.items():
        glossary_unlocks = glossary_unlocks_by_segment(instructions) if TITLE_ID == '0100f7401aa74000' else {}
        if name == 'PRG_ROUTE':
            pass
        slots = dict(SOURCE_NAME_DEFAULTS)
        slot_refs = []
        for offset, opcode, size, ident, operands in instructions:
            if opcode == 253 and len(operands) >= 2 and (operands[0][0] == 6) and (operands[1][0] == 3):
                target_slot = operands[0][1]
                if target_slot in ('1802', '0c02'):
                    if name == 'PRG_ROUTE':
                        script_targets[name][offset, 1] = NAME_DEFAULTS[target_slot]
                        events.append({'script': name, 'id': ident, 'kind': 'default_name', 'slot': target_slot, 'source': operands[1][1], 'translation': NAME_DEFAULTS[target_slot]})
                elif target_slot in ('2402', '3402'):
                    script_targets[name][offset, 1] = speaker_target(operands[1][1])
                    speaker_occurrences[operands[1][1], script_targets[name][offset, 1]] += 1
                else:
                    slots[target_slot] = operands[1][1]
            if opcode == 306 and len(operands) >= 2 and (operands[0][0] == 6) and (operands[1][0] == 3):
                default_slot = operands[0][1]
                if default_slot in NAME_DEFAULTS:
                    script_targets[name][offset, 1] = NAME_DEFAULTS[default_slot]
                    events.append({'script': name, 'id': ident, 'kind': 'default_name', 'slot': default_slot, 'source': operands[1][1], 'translation': NAME_DEFAULTS[default_slot]})
            if opcode not in (90, 252, 240, 92):
                for kind, value in operands:
                    if kind == 3:
                        source_glyph_text.update(value)
                continue
            if name in skipped_scripts:
                continue
            if opcode == 92:
                assert len(operands) >= 2 and operands[0][0] == 1
                count = int.from_bytes(bytes.fromhex(operands[0][1]), 'little')
                assert count == len(operands) - 1
                for operand_index, (kind, encoded) in enumerate(operands[1:], 1):
                    assert kind == 3
                    original = encoded
                    if name == 'PRG_ROUTE':
                        key = normalize(original.rstrip())
                        target = extra_translations.get(key, translations.get(key))
                        if target is None:
                            raise KeyError((name, ident, 'route_option', original))
                        assert not re.search('[,\\x00\\r\\n]', target)
                        script_targets[name][offset, operand_index] = target
                        translations_found['option'] += 1
                        source_glyph_text.update(original)
                        continue
                    label, separator, flag = original.rpartition(',')
                    assert separator and flag
                    key = normalize(label.rstrip())
                    target = extra_translations.get(key, translations.get(key))
                    if target is None:
                        raise KeyError((name, ident, 'option', label))
                    assert not re.search('[,\\x00\\r\\n]', target)
                    script_targets[name][offset, operand_index] = target + ',' + flag
                    translations_found['option'] += 1
                    source_glyph_text.update(original)
            elif opcode in (90, 252):
                slot_refs = [value for kind, value in operands[1:] if kind == 6] if opcode == 252 else []
                operand_index = 0
                rebuilt_text = ''
                original = operands[0][1]
                for segment_index, segment in enumerate(original.split('\\c')):
                    source, spans = visible_source(segment, slots, slot_refs)
                    source = source.strip(' \u3000')
                    source_glyph_text.update(source)
                    if not source:
                        continue
                    target = translations.get(normalize(source))
                    if target is None:
                        raise KeyError((name, ident, 'dialogue', source))
                    target, claims = restore_dynamic_names(source, target, spans)
                    if claims:
                        events.append({'script': name, 'id': ident, 'kind': 'dynamic_name', 'translation': target, 'slots': [slot for _, _, slot, _ in claims]})
                    uncorrected_target = target
                    target = preserve_source_quote_boundaries(source, target)
                    if target != uncorrected_target:
                        events.append({'script': name, 'id': ident, 'kind': 'quote_edge_restored', 'source': source, 'translation': target})
                    term_ids = glossary_unlocks.get((offset, segment_index), [])
                    if term_ids:
                        target = add_glossary_highlights(segment, target, term_ids, dictionary_titles, dictionary_terms, name, ident, events)
                        translations_found['dictionary_highlight'] += len(term_ids)
                    wrapped = wrap_text(target)
                    if operand_index:
                        rebuilt_text += '\\c' + wrapped
                    else:
                        rebuilt_text = wrapped
                    operand_index += 1
                    translations_found['dialogue_segment'] += 1
                if operand_index:
                    assert rebuilt_text.count('%s') == original.count('%s'), (name, ident, original, rebuilt_text)
                    script_targets[name][offset, 0] = rebuilt_text
                    translations_found['dialogue_operand'] += 1
            else:
                assert opcode == 240 and operands and (operands[0][0] == 3)
                original = operands[0][1]
                source, spans = visible_source(original, slots, [])
                key = normalize(source.strip(' \u3000'))
                target = translations.get(key)
                if target is None:
                    raise KeyError((name, ident, 'title', source))
                target, claims = restore_dynamic_names(source, target, spans)
                quote_source = source.strip(' \u3000')
                uncorrected_target = target
                target = preserve_source_quote_boundaries(quote_source, target)
                if target != uncorrected_target:
                    events.append({'script': name, 'id': ident, 'kind': 'quote_edge_restored', 'source': quote_source, 'translation': target})
                script_targets[name][offset, 0] = wrap_text(target)
                translations_found['title'] += 1
            for kind, value in operands:
                if kind == 3:
                    source_glyph_text.update(value)
    if strict:
        assert translations_found['dialogue_segment'] == EXPECTED_TRANSLATION_COUNTS['dialogue_segment']
        assert translations_found['title'] == EXPECTED_TRANSLATION_COUNTS['title']
        assert translations_found['option'] == EXPECTED_TRANSLATION_COUNTS['option']
        if TITLE_ID == '0100f7401aa74000':
            assert translations_found['dictionary_highlight'] == 105
    for (source, target), occurrences in sorted(speaker_occurrences.items()):
        events.append({'kind': 'speaker_label', 'source': source, 'translation': target, 'occurrences': occurrences})
    if strict:
        assert sum((event['kind'] == 'default_name' for event in events)) == EXPECTED_TRANSLATION_COUNTS['default_names']
        assert len(speaker_occurrences) == EXPECTED_TRANSLATION_COUNTS['speaker_labels']
    return (entries, scripts, script_targets, source_glyph_text, translations_found, events)

def render_glyph(font: ImageFont.FreeTypeFont, char: str, horizontal_shift: int=0):
    high = FONT_SUPERSAMPLE
    size = WIDTH * high
    image = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(image)
    ascent, descent = font.getmetrics()
    scale = high
    baseline = (size - (ascent + descent) * scale) // 2 + ascent * scale
    draw.text((size // 2, baseline), char, font=ImageFont.truetype(font.path, font.size * scale), fill=255, anchor='ms')
    image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    if horizontal_shift:
        bounds = image.getbbox()
        actual_shift = horizontal_shift
        if bounds and actual_shift < 0:
            actual_shift = max(actual_shift, -bounds[0])
        elif bounds and actual_shift > 0:
            actual_shift = min(actual_shift, WIDTH - bounds[2])
        shifted = Image.new('L', (WIDTH, HEIGHT), 0)
        shifted.paste(image, (actual_shift, 0))
        image = shifted
    assert image.getbbox() or char.isspace(), repr(char)
    return image

def cell_box(index: int):
    x = ((index & 15) + (index >> 10) * 16) * WIDTH
    y = (index >> 4 & 63) * HEIGHT
    assert x + WIDTH <= CELL_COLUMNS * WIDTH and y + HEIGHT <= CELL_ROWS * HEIGHT
    return (x, y, x + WIDTH, y + HEIGHT)

def make_font_blob(source: bytes, assignments: dict[str, tuple[bytes, int]], font_path: Path):
    image = Image.open(__import__('io').BytesIO(source)).convert('RGBA')
    assert image.size == (CELL_COLUMNS * WIDTH, CELL_ROWS * HEIGHT)
    required = set(assignments)
    with TTFont(font_path) as font:
        cmap = font.getBestCmap()
    missing = sorted((char for char in required if ord(char) not in cmap))
    assert not missing, missing
    face = ImageFont.truetype(str(font_path), FONT_RENDER_SIZE)
    for char, (_, index) in assignments.items():
        mask = render_glyph(face, char, FONT_HORIZONTAL_SHIFT)
        tile = Image.new('RGBA', (WIDTH, HEIGHT), (255, 255, 255, 0))
        tile.putalpha(mask)
        image.paste(tile, cell_box(index))
    output = __import__('io').BytesIO()
    png = Image.open(__import__('io').BytesIO(source))
    from PIL.PngImagePlugin import PngInfo
    info = PngInfo()
    if 'gamma' in png.info:
        info.add(b'gAMA', struct.pack('>I', round(float(png.info['gamma']) * 100000)))
    if 'Software' in png.info:
        info.add_text('Software', png.info['Software'])
    image.save(output, format='PNG', pnginfo=info, compress_level=6)
    result = output.getvalue()
    readback = Image.open(__import__('io').BytesIO(result)).convert('RGBA')
    assert readback.size == image.size
    for char, (_, index) in assignments.items():
        assert readback.crop(cell_box(index)).getchannel('A').tobytes() == render_glyph(face, char, FONT_HORIZONTAL_SHIFT).tobytes()
    return result

def pack_archive(entries, blobs):
    index = bytearray(b'LSDARC V.100' + struct.pack('<I', len(entries)))
    payload = bytearray()
    for entry in entries:
        blob = blobs[entry['name']]
        size = len(blob) + 2047 & ~2047
        index.extend(struct.pack('<IIII', 0, len(payload), len(blob), size))
        index.extend(entry['name'].encode('cp932') + b'\x00')
        payload.extend(blob)
        payload.extend(b'\x00' * (size - len(blob)))
    return (bytes(index), bytes(payload))

def rebuild_scripts(entries, scripts, targets, encoding):
    outputs = {}
    counts = Counter()
    for original_entry in entries:
        name = original_entry['name'].upper()
        entry, original, instructions = scripts[name]
        edits = dict(targets[name])
        rebuilt = bytearray(original[:16])
        expected = []
        for offset, opcode, size, ident, operands in instructions:
            raw_operands = parse_operand_bytes(original, offset, size)
            result_operands = []
            for operand_index, (kind, value) in enumerate(raw_operands):
                target = edits.pop((offset, operand_index), None)
                if target is not None:
                    assert kind == 3, (name, ident, operand_index, kind)
                    encoded = bytearray()
                    cursor = 0
                    while cursor < len(target):
                        if target.startswith('\\n', cursor) or target.startswith('\\c', cursor):
                            encoded.extend(target[cursor:cursor + 2].encode('cp932'))
                            cursor += 2
                            continue
                        if target.startswith('%s', cursor):
                            encoded.extend(b'%s')
                            cursor += 2
                            continue
                        char = target[cursor]
                        if char in encoding:
                            encoded.extend(encoding[char])
                        else:
                            encoded.extend(char.encode('cp932'))
                        cursor += 1
                    value = bytes(encoded)
                    counts['translated_operands'] += 1
                result_operands.append((kind, value))
            body = bytearray()
            for kind, value in result_operands:
                body.append(kind)
                body.extend(value)
                if kind == 3:
                    body.append(0)
            length = 5 + len(body)
            assert 5 <= length <= 255, (name, ident, length)
            rebuilt.extend(struct.pack('<HBH', opcode, length, ident))
            rebuilt.extend(body)
            expected.append((opcode, ident, result_operands))
        assert not edits, (name, sorted(edits)[:10])
        end = instructions[-1][0] + instructions[-1][2] if instructions else 16
        rebuilt.extend(original[end:])
        actual, error = disasm(rebuilt)
        assert error is None and len(actual) == len(instructions)
        for row, expectation in zip(actual, expected, strict=True):
            offset, opcode, size, ident, _ = row
            expected_opcode, expected_id, expected_operands = expectation
            assert (opcode, ident) == (expected_opcode, expected_id)
            assert parse_operand_bytes(rebuilt, offset, size) == expected_operands
            counts['instructions_verified'] += 1
        outputs[entry['name']] = bytes(rebuilt)
        counts['modified_scripts'] += original != rebuilt
    return (outputs, counts)

def build_patch(work: Path, database: Path, output: Path, version: str, font_path: Path):
    source_main = (work / 'exefs/main').read_bytes()
    assert source_main[64:96].hex() == BUILD_ID
    native = (work / 'main.flat').read_bytes()
    entries, scripts, targets, source_glyph_text, counts, events = prepare_translations(work, database)
    native_texts = native_utf8_strings(native)
    unicode_index = next((index for index, entry in enumerate(read_index(work / 'romfs/FONTDATA.BIN')[0]) if entry['name'] == 'UNICODE_SJIS'))
    font_entries, _ = read_index(work / 'romfs/FONTDATA.BIN')
    unicode_rows = read_unicode_table((work / 'UNICODE_SJIS.bin').read_bytes())
    unicode_codes = defaultdict(list)
    for char, code in unicode_rows:
        unicode_codes[char].append(code)
    ranges, extended, glyph_index = glyph_mapping(native)
    used_indices = set()
    source_chars = set()
    for script_name, (_, _, instructions) in scripts.items():
        for _, _, _, _, operands in instructions:
            for kind, value in operands:
                if kind != 3:
                    continue
                source_chars.update(value)
                for char in value:
                    try:
                        raw = char.encode('cp932')
                    except UnicodeEncodeError:
                        continue
                    index = glyph_index(int.from_bytes(raw, 'big'))
                    if index is not None:
                        used_indices.add(index)
    native_chars = set()
    for text in native_texts.values():
        native_chars.update(text)
    for char in native_chars:
        codes = unicode_codes.get(char, [])
        if not codes:
            try:
                codes = [char.encode('cp932')]
            except UnicodeEncodeError:
                codes = []
        for code in codes:
            index = glyph_index(int.from_bytes(code, 'big'))
            if index is not None:
                used_indices.add(index)
    visible_targets = set()
    for script_targets in targets.values():
        for target in script_targets.values():
            cursor = 0
            while cursor < len(target):
                if target.startswith('\\n', cursor) or target.startswith('\\c', cursor):
                    cursor += 2
                    continue
                if target.startswith('%s', cursor):
                    cursor += 2
                    continue
                char = target[cursor]
                if not char.isascii():
                    visible_targets.add(char)
                cursor += 1
    for target in (*PROMPTS.values(), *NATIVE_EXTRA_TEXT.values(), *NATIVE_BOOK_TEXT.values()):
        visible_targets.update((char for char in target if not char.isascii() and (not NATIVE_BYTE_TOKEN_BASE <= ord(char) <= NATIVE_BYTE_TOKEN_BASE + 255)))
    visible_targets.update('冬浦惠')
    candidates = {}
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            index = glyph_index(lead << 8 | trail)
            if index is None or index in used_indices or index in candidates:
                continue
            try:
                old_char = code.decode('cp932')
            except UnicodeDecodeError:
                continue
            if len(old_char) == 1:
                candidates[index] = code
    assert len(visible_targets) <= len(candidates), (len(visible_targets), len(candidates))
    aliases = {}
    for char, index in zip(sorted(visible_targets), sorted(candidates, reverse=True)):
        aliases[char] = (candidates[index], index)
    encoding = {char: code for char, (code, _) in aliases.items()}
    font_source = {entry['name']: (work / (entry['name'] + '.bin')).read_bytes() for entry in font_entries}
    font_new = {}
    for face in ('FONTMARU', 'FONTKIRO', 'FONTMIN'):
        font_new[face] = make_font_blob(font_source[face], aliases, font_path)
    table_additions = bytearray()
    pua_for_char = {}
    for index, char in enumerate(sorted(visible_targets)):
        pua = chr(57344 + index)
        assert pua not in unicode_codes
        pua_for_char[char] = pua
        table_additions.extend(pua.encode('utf-8') + b'\x00' + aliases[char][0] + b'\x00')
    font_new['UNICODE_SJIS'] = font_source['UNICODE_SJIS'] + bytes(table_additions)
    assert font_new['UNICODE_SJIS'].startswith(font_source['UNICODE_SJIS'])
    for char, pua in pua_for_char.items():
        assert pua.encode('utf-8') + b'\x00' + aliases[char][0] + b'\x00' in font_new['UNICODE_SJIS']
    font_index, font_archive = pack_archive(font_entries, {**font_source, **font_new})
    patched_native_strings = []
    ips_writes = {}
    all_native_targets = {**PROMPTS, **NATIVE_EXTRA_TEXT, **NATIVE_BOOK_TEXT}
    for offset, target in all_native_targets.items():
        source = native_texts.get(offset)
        assert source is not None
        source_end = native.index(0, offset)
        original_bytes = native[offset:source_end]
        assert decode_native_bytes(original_bytes) == source
        assert (re.findall('%(?:%|\\d*\\$?[dsf])', source), native_control_signature(source), native_line_indents(source), source.count('\n')) == (re.findall('%(?:%|\\d*\\$?[dsf])', target), native_control_signature(target), native_line_indents(target), target.count('\n')), (hex(offset), source, target)
        encoded_target = encode_native_bytes(''.join((pua_for_char.get(char, char) for char in target)), encoding)
        assert len(encoded_target) <= len(original_bytes), (hex(offset), len(encoded_target), len(original_bytes), target)
        assert b'\x00' not in encoded_target
        patched_bytes = encoded_target + b'\x00' * (len(original_bytes) + 1 - len(encoded_target))
        ips_writes[offset] = patched_bytes
        refs = native_references(native, offset)
        if offset in PROMPTS:
            category = 'prompt'
        elif offset in NATIVE_EXTRA_TEXT:
            category = 'ui_text'
        else:
            category = native_book_category(offset)
        patched_native_strings.append({'offset': hex(offset), 'category': category, 'source': source, 'translation': target, 'utf8_pua': ''.join((pua_for_char.get(char, char) for char in target)), 'bytes': len(original_bytes), 'references': [hex(ref) for ref in refs], 'reference_status': 'direct_pc_relative_reference_found' if refs else 'no_direct_pc_relative_reference_found; related message-pool candidate'})
    script_new, script_counts = rebuild_scripts(entries, scripts, targets, encoding)
    script_index, script_archive = pack_archive(entries, script_new)
    native_string_patch_count = len(ips_writes)
    native_code_patches = []
    for offset, replacement in sorted(NATIVE_CODE_PATCHES.items()):
        assert offset not in ips_writes
        assert 0 <= offset and offset + 256 < 16777216 and replacement
        original = native[offset:offset + len(replacement)]
        assert len(original) == len(replacement)
        assert original == NATIVE_CODE_PATCH_ORIGINALS[offset], (hex(offset), original.hex())
        ips_writes[offset] = replacement
        native_code_patches.append({'offset': hex(offset), 'original_bytes': original.hex(), 'patched_bytes': replacement.hex()})
    ips = make_ips(ips_writes)
    dictionary_highlight_events = [event for event in events if event.get('kind') == 'dictionary_highlight']
    assert len(dictionary_highlight_events) == 105
    assert {event['dictionary_entry_id'] for event in dictionary_highlight_events} == set(range(92))
    package_root = output / f'stage_v{version}'
    package = output / f'{PACKAGE_NAME}_v{version}.zip'
    assert not package_root.exists(), f'refusing to overwrite build stage: {package_root}'
    assert not package.exists(), f'refusing to overwrite package: {package}'
    romfs_root = package_root / 'atmosphere/contents' / TITLE_ID / 'romfs'
    exefs_root = package_root / 'atmosphere/exefs_patches/Tsukikage_zhCN'
    romfs_root.mkdir(parents=True, exist_ok=True)
    exefs_root.mkdir(parents=True, exist_ok=True)
    payload = {f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.BIN': script_index, f'atmosphere/contents/{TITLE_ID}/romfs/SCRDATA.ARC': script_archive, f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.BIN': font_index, f'atmosphere/contents/{TITLE_ID}/romfs/FONTDATA.ARC': font_archive, f'atmosphere/exefs_patches/Tsukikage_zhCN/{BUILD_ID.upper()}.ips': ips}
    for member, blob in payload.items():
        path = package_root / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
    sums = '\n'.join((f'{sha(blob)}  {name}' for name, blob in sorted(payload.items()))) + '\n'
    (package_root / 'SHA256SUMS.txt').write_text(sums, encoding='ascii', newline='\n')
    manifest = {'title': TITLE_NAME, 'title_id': TITLE_ID, 'base_version': BASE_VERSION, 'build_id': BUILD_ID, 'version': version, 'source_xci_sha256': SOURCE_XCI_SHA256, 'translation_zip_sha256': sha(database.read_bytes()), 'translation_sqlite_sha256': sha(sqlite_member(database)), 'font_family': 'LXGW WenKai', 'font_render_size': FONT_RENDER_SIZE, 'font_supersample': FONT_SUPERSAMPLE, 'font_horizontal_shift_px': FONT_HORIZONTAL_SHIFT, 'dialogue_line_spacing_add_px': DIALOGUE_LINE_SPACING_ADD, 'text_wrap_width_chars': WRAP_WIDTH, 'font_character_aliases': len(aliases), 'font_alias_capacity': len(candidates), 'font_indices_reserved_for_original_text': len(used_indices), 'font_aliases': {char: {'code': code.hex(), 'glyph_index': index} for char, (code, index) in sorted(aliases.items())}, 'native_private_use_aliases': {char: pua for char, pua in sorted(pua_for_char.items())}, 'native_prompt_count': len(PROMPTS), 'native_ui_text_count': len(NATIVE_EXTRA_TEXT), 'native_dictionary_term_count': sum((native_book_category(offset) == 'dictionary_term' for offset in NATIVE_BOOK_TEXT)), 'native_dictionary_entry_count': sum((native_book_category(offset) == 'dictionary_entry' for offset in NATIVE_BOOK_TEXT)), 'dictionary_unlock_entry_count': 92, 'dictionary_highlight_count': len(dictionary_highlight_events), 'native_character_profile_count': sum((native_book_category(offset) == 'character_profile' for offset in NATIVE_BOOK_TEXT)), 'native_book_text_count': len(NATIVE_BOOK_TEXT), 'native_string_count': len(patched_native_strings), 'native_code_patches': native_code_patches, 'native_prompts': [row for row in patched_native_strings if row['category'] == 'prompt'], 'native_ui_text': [row for row in patched_native_strings if row['category'] == 'ui_text'], 'native_book_text': [row for row in patched_native_strings if row['category'] in {'dictionary_term', 'dictionary_entry', 'character_profile'}], 'native_strings': patched_native_strings, 'script_counts': {**dict(counts), **dict(script_counts)}, 'modified_script_count': script_counts['modified_scripts'], 'modified_native_instructions': native_string_patch_count, 'excluded': EXCLUDED_CONTENT, 'runtime_tested': False, 'payload_sha256': {name: sha(blob) for name, blob in sorted(payload.items())}, 'events': events}
    (package_root / 'provenance.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = f"月影の鎖 -錯乱パラノイア- 简体中文剧情补丁\n\n适用：Nintendo Switch 日版，Title ID {TITLE_ID}{_ptp_config.value('text_data_db0e15af53')}"
    if README_TEXT is not None:
        readme = README_TEXT
    (package_root / 'README.txt').write_text(readme, encoding='utf-8')
    package.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(package, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(package_root.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(package_root).as_posix())
    return (package, manifest, {**dict(script_counts), **dict(counts)}, payload)

def sqlite_member(database: Path):
    with zipfile.ZipFile(database) as archive:
        member = next((name for name in archive.namelist() if name.endswith('.sqlite')))
        return archive.read(member)

def native_references(native: bytes, target: int):
    references = []
    code_end = 690272
    words = struct.unpack_from(f'<{code_end // 4}I', native)
    for index, word in enumerate(words):
        instruction = index * 4
        if word & 259981312 != 85917696:
            continue
        literal = instruction + 8 + (word & 4095 if word & 1 << 23 else -(word & 4095))
        if not 0 <= literal <= len(native) - 4:
            continue
        register = word >> 12 & 15
        relative, = struct.unpack_from('<I', native, literal)
        for later in range(index + 1, min(index + 42, len(words))):
            operation = words[later]
            if operation >> 16 & 15 != 15 or operation & 15 != register:
                continue
            if operation & 267325424 not in (9371648, 126812160, 127860736):
                continue
            absolute = later * 4 + 8 + relative & 4294967295
            if absolute == target:
                references.append(later * 4)
    return references

def make_ips(writes):
    output = bytearray(b'PATCH')
    for offset, data in sorted(writes.items()):
        assert 0 <= offset and offset + 256 < 16777216 and (0 < len(data) <= 65535)
        output.extend((offset + 256).to_bytes(3, 'big'))
        output.extend(len(data).to_bytes(2, 'big'))
        output.extend(data)
    output.extend(b'EOF')
    return bytes(output)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_57423998b4'))
    parser.add_argument('--database', type=Path, default=Path(_ptp_config.value('input_9758b2ac1b')))
    parser.add_argument('--output', type=Path, default=Path(_ptp_config.value('input_09db3d8005')))
    parser.add_argument('--version', default='0.1.0')
    parser.add_argument('--font', type=Path, default=FONT_PATH)
    args = parser.parse_args()
    package, manifest, counts, payload = build_patch(args.work, args.database, args.output, args.version, args.font)
    print(json.dumps({'package': str(package), 'bytes': package.stat().st_size, 'sha256': sha(package.read_bytes()), 'counts': counts, 'payloads': {name: sha(blob) for name, blob in payload.items()}, 'runtime_tested': manifest['runtime_tested']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
