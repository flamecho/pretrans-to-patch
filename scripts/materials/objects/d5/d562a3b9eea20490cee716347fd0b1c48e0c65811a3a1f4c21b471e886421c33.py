"""Build a private Atmosphere patch for the Japanese Switch release."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import re
import sqlite3
import struct
import sys
import unicodedata
import zipfile
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path
from rapidfuzz import fuzz, process
ROOT = Path(__file__).resolve().parents[1]
WORK = Path(_ptp_config.value('input_e366027dab'))
RELEASE_DIR = Path(_ptp_config.value('input_7aac1ae85a'))
TITLE_ID = '0100c1e0102b8000'
BUILD_ID = '0706a033bc488ba23d1ab843365039ac6b9e6bbb000000000000000000000000'
VERSION = '0.2.5'
PATCH_STEM = f'[NS-JP]忍び、恋うつつ for Nintendo Switch_简体中文补丁_v{VERSION}_Atmosphere'
PATCHED_SCRIPTS_DIR = WORK / f"patched_scripts_v{VERSION.replace('.', '_')}"
EXEFS_PATCH_NAME = 'ShinobiKoiutsutsu_CN'
PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/CONTENTS/'
BYTECODE_SKILL = Path(_ptp_config.value('input_ec8ff50ec0'))
STCM2L_EXTRACTOR = BYTECODE_SKILL / 'scripts' / 'stcm2l_extract.py'
PYTHON_PACKAGES = ROOT / '_tmp_digit_py' / 'Lib' / 'site-packages'
TOOLS = ROOT / 'tools'
if PYTHON_PACKAGES.is_dir():
    sys.path.insert(0, str(PYTHON_PACKAGES))
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(BYTECODE_SKILL / 'scripts'))
sys.path.insert(0, str(BYTECODE_SKILL / 'scripts' / '_lib'))
stcm2l_spec = importlib.util.spec_from_file_location('vn_custom_bytecode_stcm2l', STCM2L_EXTRACTOR)
if stcm2l_spec is None or stcm2l_spec.loader is None:
    raise ImportError(STCM2L_EXTRACTOR)
stcm2l = importlib.util.module_from_spec(stcm2l_spec)
stcm2l_spec.loader.exec_module(stcm2l)
import bws_ffu_font
import bws_gbnl
import gstl_native
import a64_refs
import nso_x
import shinobi_ns_localization as L
import stcm_typed_rewrite
import shinobi_ns_extract as skill_shinobi_extract
from build_bws_patch import patch_utf
from cpk import CPK
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont
JP_RE = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff]')
MACRO_RE = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
NAME_RE = re.compile('#Name\\[(\\d+)\\]')
COLOR_RE = re.compile('#Color\\[(\\d+)\\]')
TOKEN_RE = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
DICTIONARY_LINK_RE = re.compile('#Color\\[23\\]')
DICTIONARY_UNLOCK_OPS = {93444, 93460, 93476}
SPECIAL_NAME_VARIANT_OPS = {191548, 191580}
LETTER_SPACING = 6
MAX_LINE_CHARS = 26
DEFAULT_FULLWIDTH_ADVANCE = 80
MAX_LINE_ADVANCE = MAX_LINE_CHARS * (DEFAULT_FULLWIDTH_ADVANCE + LETTER_SPACING)
DIALOGUE_FONT_SIZE = 72
DIALOGUE_OUTLINE_WIDTH = 2
OPENING_PUNCTUATION = set('「『（([{“‘《〈【〖〔〘〚')
CLOSING_PUNCTUATION = set('」』）)]}、。，．！？!?；：…‥”’》〉】〗〕〙〛')
STORY_FILE_RE = re.compile('^\\d+\\.DAT$', re.IGNORECASE)
SURE_RE = re.compile('^sure\\d+$')
TEXT_PUNCTUATION = set('…‥、。，．！？!?；：()（）「」『』〈〉《》・ー～〜／\\※★☆♪◇◆■□●○―—')
STORY_WAIT = 500
STORY_GOTO = 6
KEYBOARD_KEYS = {'IDS_NAME_KANA_A', 'IDS_NAME_KANA_KA', 'IDS_NAME_KANA_SA', 'IDS_NAME_KANA_TA', 'IDS_NAME_KANA_NA', 'IDS_NAME_KANA_HA', 'IDS_NAME_KANA_MA', 'IDS_NAME_KANA_YA', 'IDS_NAME_KANA_RA', 'IDS_NAME_KANA_WA'}
KNOWN_TRANSLATION_ARTIFACTS = {'҉': ''}
REQUIRED_STORY_TRANSLATIONS = _ptp_config.value('required_story_translations_429c8fcc43')
REQUIRED_DICTIONARY_TRANSLATIONS = _ptp_config.value('required_dictionary_translations_700472d09b')

def has_japanese_script(text):
    return JP_RE.search(text) is not None

def dialogueish(text):
    return len(text) >= 8 or text[:1] in '「」『』（\u3000…'

def is_story_text(text):
    return has_japanese_script(text) or any((char in TEXT_PUNCTUATION for char in text))

def clean_story_text(text):
    expanded = NAME_RE.sub(lambda match: _default_name_for_macro(int(match.group(1))), text)
    return MACRO_RE.sub('', expanded)

def parse_stcm_commands(path):
    source_blob = path.read_bytes()
    commands, _ = stcm_typed_rewrite.layout(source_blob, generation=2)
    starts = list(commands)
    strings_by_command = defaultdict(list)
    for scan_offset, length, text, *_ in stcm2l.scan_strings(str(path)):
        field = scan_offset - 12
        command_index = bisect_right(starts, field) - 1
        if command_index < 0:
            continue
        owner = starts[command_index]
        opcode, parameter_count, command_length = commands[owner]
        if field < owner + 12 + 12 * parameter_count or field + 16 + length > owner + command_length:
            continue
        kind, words, one, object_length = struct.unpack_from('<4I', source_blob, field)
        if kind != 0 or one != 1 or object_length != length or (words * 4 != length):
            continue
        raw = source_blob[field + 16:field + 16 + length]
        zero = raw.find(b'\x00')
        if zero < 0 or any(raw[zero:]) or raw[:zero].decode('utf-8') != text:
            continue
        strings_by_command[owner].append((field, text))
    return [(offset, opcode, parameter_count, command_length, sorted(strings_by_command[offset])) for offset, (opcode, parameter_count, command_length) in commands.items()]

def classify_story_commands(records):
    opcode_counts = Counter()
    for _, opcode, parameter_count, _, strings in records:
        if parameter_count != 1:
            continue
        for _, text in strings:
            if has_japanese_script(text) and dialogueish(text) and (not SURE_RE.match(text)):
                opcode_counts[opcode] += 1
    text_op = opcode_counts.most_common(1)[0][0] if opcode_counts else None
    name_leads = Counter()
    for index, (_, opcode, parameter_count, _, strings) in enumerate(records):
        if opcode == text_op or parameter_count != 1 or len(strings) != 1:
            continue
        candidate = clean_story_text(strings[0][1])
        if len(candidate) > 14 or any((char in candidate for char in '「」『』（）\u3000…')):
            continue
        for _, next_opcode, _, _, next_strings in records[index + 1:]:
            if next_opcode in (STORY_WAIT, STORY_GOTO):
                break
            if next_opcode == text_op and next_strings:
                name_leads[opcode] += 1
                break
    name_op = name_leads.most_common(1)[0][0] if name_leads else None
    if name_op and name_leads[name_op] < 3:
        name_op = None
    array_ops = set()
    for _, opcode, parameter_count, _, strings in records:
        if parameter_count < 4 or opcode in (text_op, name_op):
            continue
        visible = [text for _, text in strings if has_japanese_script(text) and dialogueish(text) and (not SURE_RE.match(text))]
        if len(visible) >= 3:
            array_ops.add(opcode)
    return (text_op, name_op, array_ops)

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def normalized_key(text: str) -> str:
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

def jp_text(text: str) -> bool:
    return JP_RE.search(text) is not None

def discover_translation_archive() -> Path:
    root = Path(_ptp_config.value('input_6fcfc1bf4e'))
    title_token = '忍び、恋うつつ'
    matches = [path for path in root.glob('*.zip') if title_token in path.name and '20261025' in path.name]
    if len(matches) != 1:
        raise AssertionError(('expected one title translation ZIP', [path.name for path in matches]))
    return matches[0]

def extract_translation_database(archive: Path, work: Path) -> Path:
    with zipfile.ZipFile(archive) as zip_file:
        database_names = [name for name in zip_file.namelist() if name.endswith('.sqlite')]
        if len(database_names) != 1:
            raise AssertionError(('translation database member count', database_names))
        output = work / 'translation.sqlite'
        payload = zip_file.read(database_names[0])
        if output.exists():
            if output.read_bytes() != payload:
                raise FileExistsError(output)
        else:
            output.write_bytes(payload)
    return output

def load_translation_index(database: Path):
    exact: dict[str, list[tuple[int, str]]] = defaultdict(list)
    normalized: dict[str, list[tuple[str, int, str]]] = defaultdict(list)
    corrections = []
    connection = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        rows = connection.execute('SELECT id, source, machineTrans FROM artificialtrans ORDER BY id')
        record_count = 0
        for record_id, source, machine_json in rows:
            record_count += 1
            translation = json.loads(machine_json).get('rengong')
            if not translation:
                continue
            original_translation = translation
            for artifact, replacement in KNOWN_TRANSLATION_ARTIFACTS.items():
                translation = translation.replace(artifact, replacement)
            if translation != original_translation:
                corrections.append({'record_id': record_id, 'source': source, 'original_target': original_translation, 'target': translation, 'removed_characters': [f'U+{ord(char):04X}' for char in KNOWN_TRANSLATION_ARTIFACTS if char in original_translation]})
            exact[source].append((record_id, translation))
            normalized[normalized_key(source)].append((source, record_id, translation))
    finally:
        connection.close()
    exact_conflicts = {source: values for source, values in exact.items() if len({translation for _, translation in values}) > 1}
    if exact_conflicts:
        raise AssertionError(('exact source conflicts', list(exact_conflicts.items())[:10]))
    return (exact, normalized, record_count, corrections)
_FUZZY_KEY_CACHE = {}

def resolve_translation(source: str, exact, normalized, allow_fuzzy=False):
    exact_rows = exact.get(source, [])
    if exact_rows:
        translated = {target for _, target in exact_rows}
        if len(translated) != 1:
            raise AssertionError(('ambiguous exact translation', source, sorted(translated)))
        return (next(iter(translated)), 'sqlite.rengong.exact', exact_rows[0][0], source)
    candidates = normalized.get(normalized_key(source), [])
    targets = {target for _, _, target in candidates}
    if len(targets) == 1:
        candidate = candidates[0]
        return (next(iter(targets)), 'sqlite.rengong.whitespace-normalized', candidate[1], candidate[0])
    if allow_fuzzy:
        query = normalized_key(source)
        cache_key = id(normalized)
        fuzzy_keys = _FUZZY_KEY_CACHE.get(cache_key)
        if fuzzy_keys is None:
            fuzzy_keys = tuple(normalized)
            _FUZZY_KEY_CACHE[cache_key] = fuzzy_keys
        matches = process.extract(query, fuzzy_keys, scorer=fuzz.ratio, limit=5, score_cutoff=92)
        if matches:
            normalized_source, score, _ = matches[0]
            if len(matches) > 1 and matches[1][1] >= score - 4:
                return None
            fuzzy_rows = normalized[normalized_source]
            fuzzy_targets = {target for _, _, target in fuzzy_rows}
            if len(fuzzy_targets) != 1:
                return None
            candidate = fuzzy_rows[0]
            return (next(iter(fuzzy_targets)), 'sqlite.rengong.fuzzy', candidate[1], candidate[0])
    return None

def resolve_story_translation(source, group, exact, normalized):
    resolved = resolve_translation(source, exact, normalized, allow_fuzzy=_group_has_protagonist_name(group))
    if resolved:
        return resolved
    target = L.NAME_VARIANT_TRANSLATIONS.get(source) or L.TUTORIAL_TRANSLATIONS.get(source)
    if target:
        return (target, 'model-manual', '', source)
    return None

def source_text(source_fields):
    pieces = []
    for index, (_, value) in enumerate(source_fields):
        cleaned = clean_story_text(value)
        pieces.append(cleaned.lstrip('\u3000') if index else cleaned)
    return ''.join(pieces)

def _period_length(items):
    item_count = len(items)
    for period in range(1, item_count // 2 + 1):
        if item_count % period:
            continue
        if all((clean_story_text(items[index]['base'][1]) == clean_story_text(items[index % period]['base'][1]) for index in range(item_count))):
            return period
    return item_count

def _split_variant_indices(strings):
    string_count = len(strings)
    if string_count < 2 or string_count % 2:
        return (list(range(string_count)), [])
    half = string_count // 2
    matching = sum((clean_story_text(strings[index]) == clean_story_text(strings[index + half]) for index in range(half)))
    if matching < max(1, half - 1):
        return (list(range(string_count)), [])
    if any(('#Name[' in value for value in strings[half:])):
        return (list(range(half, string_count)), list(range(half)))
    return (list(range(half)), list(range(half, string_count)))

def _field_header(field):
    return field

def _make_group(variants, kind='scenario'):
    source = source_text(variants[0])
    if not source.strip():
        return None
    return {'source': source, 'variants': variants, 'kind': kind}

def extract_groups(records, text_op, name_op, array_ops):
    groups = []
    current = []

    def flush():
        nonlocal current
        if not current:
            return
        items = current
        current = []
        period = _period_length(items)
        cycle_count = len(items) // period
        for cycle in range(cycle_count):
            cycle_items = items[cycle * period:(cycle + 1) * period]
            base_fields = [_field_header(item['base']) for item in cycle_items]
            variant_sets = [base_fields]
            alternative_count = max((len(item['alternatives']) for item in cycle_items), default=0)
            for alternative_index in range(alternative_count):
                fields = []
                changed = False
                for item in cycle_items:
                    alternatives = item['alternatives']
                    if alternative_index < len(alternatives):
                        fields.append(_field_header(alternatives[alternative_index]))
                        changed = True
                    else:
                        fields.append(_field_header(item['base']))
                if changed:
                    variant_sets.append(fields)
            group = _make_group(variant_sets)
            if group:
                groups.append(group)
    for command_offset, opcode, parameter_count, command_length, string_fields in records:
        if opcode in (STORY_WAIT, STORY_GOTO):
            flush()
            continue
        if not string_fields:
            continue
        strings = [value for _, value in string_fields]
        if any((SURE_RE.match(value) for value in strings)):
            choices = [(offset, value) for offset, value in string_fields if not SURE_RE.match(value) and has_japanese_script(value)]
            if choices:
                flush()
                for choice in choices:
                    group = _make_group([[_field_header(choice)]], kind='choice')
                    if group:
                        groups.append(group)
            continue
        if opcode == name_op:
            continue
        if opcode == text_op:
            current.extend(({'base': field, 'alternatives': []} for field in string_fields if skill_shinobi_extract.is_text(field[1]) and dialogueish(field[1])))
            continue
        if opcode in array_ops:
            selected = [(offset, value) for offset, value in string_fields if has_japanese_script(value) and dialogueish(value)]
            if not selected:
                selected = list(string_fields)
            if len(string_fields) >= 2 and len(string_fields) % 2 == 0:
                selected_indices, alternate_indices = _split_variant_indices(strings)
                selected = [string_fields[index] for index in selected_indices if skill_shinobi_extract.is_text(strings[index])]
                for selected_index in selected_indices:
                    selected_field = string_fields[selected_index]
                    if not skill_shinobi_extract.is_text(selected_field[1]):
                        continue
                    alternative_position = selected_indices.index(selected_index)
                    alternative = string_fields[alternate_indices[alternative_position]] if alternate_indices else None
                    current.append({'base': selected_field, 'alternatives': [alternative] if alternative else []})
            else:
                current.extend(({'base': field, 'alternatives': []} for field in selected))
    flush()
    return groups

def compare_group_extraction(records, text_op, name_op, array_ops, groups):
    if any((not group['source'].strip() for group in groups)):
        raise AssertionError(('empty STCM2L display group', len(groups)))
    if any((group['kind'] not in ('scenario', 'choice') for group in groups)):
        raise AssertionError(('unknown STCM2L display group kind', text_op, name_op, array_ops))

def extract_skill_story_rows(records, text_op, name_op, array_ops):
    rows = skill_shinobi_extract.boxes(records, text_op, name_op, array_ops)
    output = []
    pending = 0
    for row in rows:
        if skill_shinobi_extract.SYS.search(row):
            pending = 6
            continue
        if pending and row in ('はい', 'いいえ'):
            pending -= 1
            continue
        pending = 0
        output.append(row)
    return output

def _group_has_dictionary_link(group):
    return any((DICTIONARY_LINK_RE.search(value) for variant in group['variants'] for _, value in variant))

def _group_has_protagonist_name(group):
    return any((NAME_RE.search(value) for variant in group['variants'] for _, value in variant))

def select_skill_story_groups(groups, rows, archive, relative_script):
    remaining = Counter(rows)
    selected = []
    selected_indices = set()
    row_sources = set(rows)
    for group_index, group in enumerate(groups):
        candidates = [source_text(variant) for variant in group['variants']]
        source = next((candidate for candidate in candidates if remaining[candidate]), None)
        if source is None:
            continue
        remaining[source] -= 1
        selected.append({**group, 'source': source, 'dictionary_link': _group_has_dictionary_link(group)})
        selected_indices.add(group_index)
    if +remaining:
        raise AssertionError(('skill extractor rows lack typed writeback groups', archive, relative_script, list((+remaining).items())[:12]))
    if Counter((group['source'] for group in selected)) != Counter(rows):
        raise AssertionError(('skill extraction/group coverage mismatch', archive, relative_script, len(rows), len(selected)))
    for group_index, group in enumerate(groups):
        if group_index in selected_indices or not _group_has_dictionary_link(group):
            continue
        candidates = [(source_text(variant), variant) for variant in group['variants']]
        source = next((candidate for candidate, variant in candidates if candidate in row_sources and any((DICTIONARY_LINK_RE.search(value) for _, value in variant))), None)
        if source is not None:
            selected.append({**group, 'source': source, 'dictionary_link': True, 'dictionary_link_duplicate': True})
            selected_indices.add(group_index)
    uncovered_links = []
    for group_index, group in enumerate(groups):
        if group_index in selected_indices or not _group_has_dictionary_link(group):
            continue
        if any((source_text(variant) in row_sources and any((DICTIONARY_LINK_RE.search(value) for _, value in variant)) for variant in group['variants'])):
            uncovered_links.append(group['source'])
    if uncovered_links:
        raise AssertionError(('dictionary-linked story copies lack translation rows', archive, relative_script, uncovered_links[:12]))
    return selected

def _dictionary_unlock_ops_for_group(group, records, field_owners):
    record_indices = {record[0]: index for index, record in enumerate(records)}
    found_ops = set()
    for variant in group['variants']:
        for field, value in variant:
            if not DICTIONARY_LINK_RE.search(value):
                continue
            owner = field_owners[field]
            for record in reversed(records[:record_indices[owner]]):
                if record[1] in DICTIONARY_UNLOCK_OPS:
                    found_ops.add(record[1])
                    break
                if record[1] in (STORY_WAIT, STORY_GOTO):
                    break
    return found_ops

def _default_name_for_macro(name_id):
    if name_id == 1:
        return '片桐'
    if name_id == 2:
        return 'かえで'
    raise AssertionError(('unknown protagonist-name macro', name_id))

def _expanded_target_name_for_macro(name_id):
    if name_id == 1:
        return '片桐'
    if name_id == 2:
        return '枫'
    raise AssertionError(('unknown protagonist-name macro', name_id))

def _visible_raw(raw):
    expanded = NAME_RE.sub(lambda match: _default_name_for_macro(int(match.group(1))), raw)
    return MACRO_RE.sub('', expanded)

def restore_name_macros(target, source_fields, fallback_counter=None):
    source_macros = []
    source_length = 0
    for field_index, (_, raw) in enumerate(source_fields):
        visible = _visible_raw(raw)
        if field_index:
            visible = visible.lstrip('\u3000')
        for match in NAME_RE.finditer(raw):
            prefix = _visible_raw(raw[:match.start()])
            if field_index:
                prefix = prefix.lstrip('\u3000')
            source_macros.append((int(match.group(1)), source_length + len(prefix)))
        source_length += len(visible)
    expected = [name_id for name_id, _ in source_macros]
    if not expected:
        return NAME_RE.sub(lambda match: _expanded_target_name_for_macro(int(match.group(1))), target)
    present = [int(match.group(1)) for match in NAME_RE.finditer(target)]
    if present == expected:
        return target
    if present:
        raise AssertionError(('name macro count changed', expected, present, target))
    target_visible = _target_visible(target)
    target_tokens = _tokenize_markup(target, None)
    events = []
    search_from = 0
    fallback_events = 0
    for name_id, source_position in source_macros:
        localized_name = _expanded_target_name_for_macro(name_id)
        found = target.find(localized_name, search_from)
        if found < 0:
            found = -1
        if found >= 0:
            events.append((found, len(localized_name), f'#Name[{name_id}]'))
            search_from = found + len(localized_name)
        else:
            source_fraction = source_position / max(1, source_length)
            visible_position = round(source_fraction * len(target_visible))
            string_position = _visible_to_string_position(target_tokens, visible_position)
            string_position = max(string_position, search_from)
            events.append((string_position, 0, f'#Name[{name_id}]'))
            search_from = string_position
            fallback_events += 1
    output_parts = []
    cursor = 0
    for position, remove_length, macro in sorted(events, key=lambda item: item[0]):
        if position < cursor:
            raise AssertionError(('dynamic-name insertion order regressed', position, cursor, target))
        output_parts.append(target[cursor:position])
        output_parts.append(macro)
        cursor = position + remove_length
    output_parts.append(target[cursor:])
    output = ''.join(output_parts)
    actual = [int(match.group(1)) for match in NAME_RE.finditer(output)]
    if actual != expected:
        raise AssertionError(('dynamic name order changed', expected, actual, output))
    if fallback_counter is not None:
        fallback_counter['proportional_insertions'] += fallback_events
    return output

def _source_color_events(source_fields):
    events = []
    source_visible_parts = []
    cumulative = 0
    active_color = None
    active_start = None
    spans = []
    for field_index, (_, raw) in enumerate(source_fields):
        visible = _visible_raw(raw)
        if field_index:
            visible = visible.lstrip('\u3000')
        for match in COLOR_RE.finditer(raw):
            prefix = _visible_raw(raw[:match.start()])
            if field_index:
                prefix = prefix.lstrip('\u3000')
            position = cumulative + len(prefix)
            color = int(match.group(1))
            events.append((position, match.group(0)))
            if color not in (7, 24) and active_color is None:
                active_color = color
                active_start = position
            elif color == 7 and active_color is not None:
                span_start = active_start if active_start is not None else position
                spans.append({'color': active_color, 'start': span_start, 'end': position})
                active_color = None
                active_start = None
        source_visible_parts.append(visible)
        cumulative += len(visible)
    return (events, spans, ''.join(source_visible_parts))

def _target_visible(target):
    expanded = NAME_RE.sub(lambda match: _expanded_target_name_for_macro(int(match.group(1))), target)
    return MACRO_RE.sub('', expanded)

def _target_position_for_source_span(target_visible, start_fraction, end_fraction):
    length = len(target_visible)
    desired_start = round(max(0.0, min(1.0, start_fraction)) * length)
    desired_end = round(max(0.0, min(1.0, end_fraction)) * length)
    if desired_end <= desired_start and length:
        desired_end = min(length, desired_start + 1)
    return (desired_start, desired_end)

def _dictionary_link_translation(source_span, exact, normalized):
    translated_span = L.translate_dialogue_control_span(source_span) or L.GLOSSARY_TERMS.get(source_span)
    if translated_span:
        return translated_span
    result = resolve_translation(source_span, exact, normalized)
    return result[0] if result else None

def _find_colored_span(target_visible, source_span, start_fraction, exact, normalized):
    translated_span = _dictionary_link_translation(source_span, exact, normalized)
    if not translated_span:
        return None
    positions = []
    search_from = 0
    while True:
        found = target_visible.find(translated_span, search_from)
        if found < 0:
            break
        positions.append(found)
        search_from = found + 1
    if not positions:
        return None
    start = min(positions, key=lambda value: abs(value / max(1, len(target_visible)) - start_fraction))
    return (start, start + len(translated_span))

def _replace_visible_span(target, start, end, replacement):
    tokens = _tokenize_markup(target, None)
    start_position = _visible_to_string_position(tokens, start)
    end_position = _visible_to_string_position(tokens, end)
    return target[:start_position] + replacement + target[end_position:]

def _inject_markup_events(target, events):
    tokens = _tokenize_markup(target, None)
    insertions = defaultdict(list)
    for visible_position, token in events:
        string_position = _visible_to_string_position(tokens, visible_position)
        insertions[string_position].append(token)
    output = []
    cursor = 0
    for string_position in sorted(insertions):
        if string_position < cursor:
            raise AssertionError(('markup event order regressed', string_position, cursor))
        output.append(target[cursor:string_position])
        output.extend(insertions[string_position])
        cursor = string_position
    output.append(target[cursor:])
    return ''.join(output)

def restore_color_macros(target, source_fields, exact, normalized):
    source_events, spans, source_visible = _source_color_events(source_fields)
    if not source_events:
        return target
    target_visible = _target_visible(target)
    for span in spans:
        if span['color'] != 23:
            continue
        source_span = source_visible[span['start']:span['end']]
        translated_span = _dictionary_link_translation(source_span, exact, normalized)
        if not translated_span:
            raise AssertionError(('dictionary-linked term lacks a glossary translation', source_span))
        source_fraction = span['start'] / max(1, len(source_visible))
        term_matches = []
        aliases = list(L.GLOSSARY_INLINE_ALIASES.get(source_span, ()))
        database_alias = resolve_translation(source_span, exact, normalized)
        if database_alias and database_alias[0] != translated_span:
            aliases.append(database_alias[0])
        for term in dict.fromkeys([translated_span, *aliases]):
            is_alias = term != translated_span
            search_from = 0
            while True:
                found = target_visible.find(term, search_from)
                if found < 0:
                    break
                term_matches.append((found, found + len(term), is_alias))
                search_from = found + 1
        if not term_matches:
            raise AssertionError(('dictionary-linked term has no matching target text', source_span, translated_span, target))
        term_start, term_end, is_alias = min(term_matches, key=lambda match: abs(match[0] / max(1, len(target_visible)) - source_fraction))
        if is_alias:
            target = _replace_visible_span(target, term_start, term_end, translated_span)
        target_visible = _target_visible(target)
    target_length = len(target_visible)
    source_length = max(1, len(source_visible))
    event_positions = [(round(position * target_length / source_length), token) for position, token in source_events]
    for span in spans:
        start_fraction = span['start'] / source_length
        end_fraction = span['end'] / source_length
        source_span = source_visible[span['start']:span['end']]
        found = _find_colored_span(target_visible, source_span, start_fraction, exact, normalized)
        if found is None:
            continue
        for event_index, (source_position, token) in enumerate(source_events):
            if token == f"#Color[{span['color']}]" and source_position == span['start']:
                event_positions[event_index] = (found[0], token)
                break
        for event_index, (source_position, token) in enumerate(source_events):
            if token == '#Color[7]' and source_position == span['end']:
                event_positions[event_index] = (found[1], token)
                break
    patched = _inject_markup_events(target, event_positions)
    source_link_terms = [_dictionary_link_translation(source_visible[span['start']:span['end']], exact, normalized) for span in spans if span['color'] == 23]
    target_link_terms = [_target_visible(match.group(1)) for match in re.finditer('#Color\\[23\\](.*?)#Color\\[7\\]', patched)]
    if target_link_terms != source_link_terms:
        raise AssertionError(('dictionary-link target text mismatch', source_link_terms, target_link_terms, patched))
    return patched

def _tokenize_markup(text, font, spacing=0):
    result = []
    cursor = 0
    for match in TOKEN_RE.finditer(text):
        result.extend(({'text': char, 'width': _glyph_advance(char, font, spacing)} for char in text[cursor:match.start()]))
        token = match.group(0)
        if token.startswith('#Name['):
            name_id = int(NAME_RE.fullmatch(token).group(1))
            width = sum((_glyph_advance(char, font, spacing) for char in _expanded_target_name_for_macro(name_id)))
        else:
            width = 0
        result.append({'text': token, 'width': width})
        cursor = match.end()
    result.extend(({'text': char, 'width': _glyph_advance(char, font, spacing)} for char in text[cursor:]))
    return result

def _glyph_advance(char, font, spacing=0):
    if font is None:
        return 1
    key = bws_ffu_font.utf8key(char)
    index = font.mapping.get(key)
    if index is None:
        return DEFAULT_FULLWIDTH_ADVANCE + spacing
    return font.glyphs[index][0] + spacing

def _visible_to_string_position(tokens, visible_position):
    visible = 0
    text_position = 0
    for token in tokens:
        if visible >= visible_position:
            return text_position
        width = token['width']
        if width and visible + width > visible_position:
            return text_position if visible_position - visible <= width / 2 else text_position + len(token['text'])
        visible += width
        text_position += len(token['text'])
    return text_position

def _source_advance(text, font):
    return sum((_glyph_advance(char, font) for char in text))

def _edge_character(tokens, reverse=False):
    items = reversed(tokens) if reverse else iter(tokens)
    for token in items:
        value = token['text']
        if len(value) == 1:
            return value
    return ''

def _allowed_boundaries(tokens):
    allowed = [True] * (len(tokens) + 1)
    active_color = False
    for index, token in enumerate(tokens):
        value = token['text']
        if value.startswith('#Color['):
            code = int(COLOR_RE.fullmatch(value).group(1))
            if code not in (7, 24):
                active_color = True
                allowed[index + 1] = False
            elif code == 7 and active_color:
                active_color = False
                allowed[index + 1] = True
        if active_color:
            allowed[index + 1] = False
    return allowed

def _split_markup(text, source_fields, font, target_spacing=0, max_width=MAX_LINE_ADVANCE):
    tokens = _tokenize_markup(text, font, target_spacing)
    target_total = sum((token['width'] for token in tokens))
    source_widths = []
    source_prefixes = []
    for index, (_, raw) in enumerate(source_fields):
        visible = _visible_raw(raw)
        leading = len(visible) - len(visible.lstrip('\u3000'))
        source_prefixes.append('\u3000' * leading if index else '')
        if index:
            visible = visible.lstrip('\u3000')
        source_widths.append(_source_advance(visible, font))
    if not sum(source_widths):
        source_widths = [80] * len(source_fields)
    continuation_prefix = source_prefixes[-1] if len(source_prefixes) > 1 else ''
    continuation_width = _source_advance(continuation_prefix, font) + len(continuation_prefix) * target_spacing
    allowed = _allowed_boundaries(tokens)
    selected = None
    minimum_line_count = 1
    while target_total + max(0, minimum_line_count - 1) * continuation_width > max_width * minimum_line_count:
        minimum_line_count += 1
    maximum_line_count = max(minimum_line_count, len(tokens))
    for line_count in range(minimum_line_count, maximum_line_count + 1):
        prefixes = [''] + [continuation_prefix] * (line_count - 1)
        boundaries = [0]
        failed = False
        previous_advance = 0
        for slot_index in range(line_count - 1):
            prefix_width = _source_advance(prefixes[slot_index], font) + len(prefixes[slot_index]) * target_spacing
            line_capacity = max_width - prefix_width
            remaining_slots = line_count - slot_index - 1
            remaining_capacity = max_width - continuation_width
            cumulative = 0
            candidates = []
            for boundary, token in enumerate(tokens, start=1):
                cumulative += token['width']
                if boundary <= boundaries[-1] or not allowed[boundary]:
                    continue
                segment_advance = cumulative - previous_advance
                if segment_advance > line_capacity or target_total - cumulative > remaining_slots * remaining_capacity:
                    continue
                before = _edge_character(tokens[boundaries[-1]:boundary], reverse=True)
                after = _edge_character(tokens[boundary:])
                penalty = (20 if before in OPENING_PUNCTUATION else 0) + (20 if after in CLOSING_PUNCTUATION else 0)
                if before in '。！？!?':
                    penalty -= 500
                elif before in '、，；：':
                    penalty -= 120
                candidates.append((abs(line_capacity - segment_advance) + penalty, boundary))
            if not candidates:
                failed = True
                break
            boundary = min(candidates)[1]
            boundaries.append(boundary)
            previous_advance = sum((token['width'] for token in tokens[:boundary]))
        if not failed:
            boundaries.append(len(tokens))
            selected = (line_count, prefixes, boundaries)
            break
    if selected is None:
        raise AssertionError(('cannot reflow translated page into native soft-line slots', target_total, source_widths, len(tokens), text))
    line_count, prefixes, boundaries = selected
    parts = []
    widths = []
    for index, (start, end) in enumerate(zip(boundaries, boundaries[1:])):
        text_part = ''.join((token['text'] for token in tokens[start:end]))
        prefix = prefixes[index]
        if prefix and text_part.startswith(prefix):
            prefix = ''
        if not text_part:
            prefix = ''
        parts.append(prefix + text_part)
        prefix_width = _source_advance(prefix, font) + len(prefix) * target_spacing
        widths.append(prefix_width + sum((token['width'] for token in tokens[start:end])))
    reconstructed = ''.join((part[len(prefixes[index]):] if index and part.startswith(prefixes[index]) else part for index, part in enumerate(parts)))
    if reconstructed != text:
        raise AssertionError(('translated slots did not reconstruct', text, reconstructed, parts))
    if any((width > max_width for width in widths)):
        raise AssertionError(('reflow exceeded max line advance', max_width, max(widths), text))
    overflow = sum((max(0, widths[index] - source_widths[index]) for index in range(min(len(widths), len(source_widths)))))
    return (parts, {'source_widths': source_widths, 'target_widths': widths, 'source_advance': sum(source_widths), 'target_advance': target_total, 'source_slot_excess_advance': overflow, 'max_line_advance': max(widths, default=0), 'soft_line_slots': len(parts), 'additional_soft_line_slots': max(0, line_count - len(source_fields)), 'removed_soft_line_slots': max(0, len(source_fields) - line_count), 'max_line_limit': max_width})

def rewrite_stcm_soft_lines(original, targets, additions, encoding='utf-8'):
    rewritten, rewrite_proof = stcm_typed_rewrite.rewrite_soft(original, targets, additions, encoding)
    actual, inverse_proof = stcm_typed_rewrite.verify_soft(original, rewritten, targets, additions, encoding)
    if actual != targets:
        raise AssertionError(('soft-line typed rewrite readback differs', len(actual), len(targets)))
    inverse_proof['rewrite_proof'] = rewrite_proof
    return (rewritten, inverse_proof)

def find_soft_line_insertion_point(source_blob, fields, field_owners, command_shapes, reference_targets, text_op):
    last_field_index = {}
    for index, (field, _) in enumerate(fields):
        last_field_index[field_owners[field]] = index
    candidates = []
    for owner, index in last_field_index.items():
        opcode, parameter_count, command_length = command_shapes[owner]
        if opcode != text_op or parameter_count != 1:
            continue
        pointer = struct.unpack_from('<I', source_blob, owner + 12)[0]
        prefix = pointer - owner
        call_flag = struct.unpack_from('<I', source_blob, owner - 4)[0]
        trailing_flag = struct.unpack_from('<I', source_blob, owner + command_length - 4)[0]
        if trailing_flag not in (0, 1):
            continue
        if opcode == 1210:
            supported_shape = prefix == 24 and call_flag == 0
        else:
            supported_shape = prefix in (24, 40) and call_flag == 1
        if supported_shape and owner + command_length - 4 not in reference_targets:
            candidates.append((index, owner, opcode))
    return max(candidates, default=None, key=lambda candidate: candidate[0])

def translate_nameplate(raw):
    output = []
    cursor = 0
    for match in MACRO_RE.finditer(raw):
        output.append(L.translate_nameplate_text(raw[cursor:match.start()]))
        output.append(match.group(0))
        cursor = match.end()
    output.append(L.translate_nameplate_text(raw[cursor:]))
    return ''.join(output)

def translate_story_scripts(work, exact, normalized, source_font):
    stats = Counter()
    ledger = []
    name_macro_stats = Counter()
    changed = {'STORY_01': {}, 'STORY_02': {}}
    metrics = Counter()
    translated_lookup = {}
    extraction_rows = []
    extraction_matches = Counter()
    required_story_matches = Counter()
    name_variant_matches = Counter()
    unresolved_unique = set()
    nameplate_seen = {}
    for archive, subfolder in (('STORY_01', 's1'), ('STORY_02', 's2')):
        script_root = work / subfolder / 'SCRIPT'
        story_paths = sorted((path for path in script_root.glob('*.DAT') if STORY_FILE_RE.match(path.name)))
        stats[f'{archive.lower()}_numeric_scripts'] = len(story_paths)
        for path in story_paths:
            source_blob = path.read_bytes()
            records = parse_stcm_commands(path)
            text_op, name_op, array_ops = skill_shinobi_extract.classify(records)
            groups = extract_groups(records, text_op, name_op, array_ops)
            compare_group_extraction(records, text_op, name_op, array_ops, groups)
            relative_script = path.relative_to(script_root).as_posix()
            skill_rows = extract_skill_story_rows(records, text_op, name_op, array_ops)
            groups = select_skill_story_groups(groups, skill_rows, archive, relative_script)
            file_targets = {}
            file_additions = []
            field_owners = {field: command_offset for command_offset, _, _, _, fields in records for field, _ in fields}
            command_shapes = {command_offset: (opcode, parameter_count, command_length) for command_offset, opcode, parameter_count, command_length, _ in records}
            dictionary_unlock_signature = [(opcode, parameter_count, command_length) for _, opcode, parameter_count, command_length, _ in records if opcode in DICTIONARY_UNLOCK_OPS]
            stats['dictionary_unlock_commands_seen'] += len(dictionary_unlock_signature)
            _, typed_references = stcm_typed_rewrite.layout(source_blob, generation=2)
            reference_targets = {struct.unpack_from('<I', source_blob, offset)[0] for offset in typed_references}
            for group in groups:
                if group['dictionary_link']:
                    group['dictionary_unlock_opcodes'] = _dictionary_unlock_ops_for_group(group, records, field_owners)
            extracted_rows = [group['source'] for group in groups]
            extraction_rows.extend(((archive, relative_script, row) for row in extracted_rows))
            for group in groups:
                row = group['source']
                is_name_variant_group = _group_has_protagonist_name(group) and any((command_shapes[field_owners[field]][0] in SPECIAL_NAME_VARIANT_OPS for variant in group['variants'] for field, _ in variant))
                if is_name_variant_group:
                    stats['special_name_variant_groups'] += 1
                resolved = resolve_story_translation(row, group, exact, normalized)
                if resolved:
                    extraction_matches[resolved[1]] += 1
                    if is_name_variant_group:
                        stats[f'special_name_variant_{resolved[1]}'] += 1
                else:
                    extraction_matches['untranslated'] += 1
                    unresolved_unique.add(row)
            for group in groups:
                source = group['source']
                resolved = resolve_story_translation(source, group, exact, normalized)
                if resolved:
                    target, origin, record_id, matched_source = resolved
                else:
                    stats['unmatched_script_groups'] += 1
                    unresolved_unique.add(source)
                    continue
                if '\r' in target or '\n' in target or '\x00' in target:
                    raise AssertionError(('unsupported line break in translation', source, target))
                translated_lookup[source] = {'target': target, 'origin': origin, 'record_id': record_id, 'matched_source': matched_source}
                stats['translated_script_groups'] += 1
                stats[f'translation_{origin}'] += 1
                stats[f"group_kind_{group['kind']}"] += 1
                if group['dictionary_link']:
                    stats['dictionary_link_groups_translated'] += 1
                    stats['dictionary_link_duplicate_groups_translated'] += bool(group.get('dictionary_link_duplicate'))
                    stats['dictionary_link_groups_with_unlock_command'] += bool(group['dictionary_unlock_opcodes'])
                if origin == 'model-manual':
                    selectors = []
                    for variant in group['variants']:
                        selectors.extend((f'0x{field[0]:x}' for field in variant))
                    ledger.append([record_id, f'{archive}.cpk:SCRIPT/{relative_script}', ';'.join(dict.fromkeys(selectors)), source, target, group['kind'], 'current-model direct translation', 'source click/page and typed fields retained', 'manual-translation'])
                elif origin == 'sqlite.rengong.fuzzy':
                    selectors = []
                    for variant in group['variants']:
                        selectors.extend((f'0x{field[0]:x}' for field in variant))
                    ledger.append([record_id, f'{archive}.cpk:SCRIPT/{relative_script}', ';'.join(dict.fromkeys(selectors)), source, target, 'dialogue containing a protagonist-name variable', f'unique RapidFuzz match to SQLite source: {matched_source}', 'dynamic #Name macros restored from source fields', 'fuzzy-match-unique'])
                for variant_index, variant_fields in enumerate(group['variants']):
                    target_variant = restore_name_macros(target, variant_fields, name_macro_stats)
                    target_variant = restore_color_macros(target_variant, variant_fields, exact, normalized)
                    _, source_color_spans, _ = _source_color_events(variant_fields)
                    stats['dictionary_link_terms_validated'] += sum((span['color'] == 23 for span in source_color_spans))
                    if source in REQUIRED_STORY_TRANSLATIONS:
                        visible_target = clean_story_text(target_variant)
                        expected_target = REQUIRED_STORY_TRANSLATIONS[source]
                        if visible_target != expected_target:
                            raise AssertionError(('flagged story translation mismatch', source, expected_target, visible_target))
                        required_story_matches[source] += 1
                    if source in L.NAME_VARIANT_TRANSLATIONS:
                        visible_target = _target_visible(target_variant)
                        expected_target = L.NAME_VARIANT_TRANSLATIONS[source]
                        if visible_target != expected_target:
                            raise AssertionError(('flagged name-variant translation mismatch', source, expected_target, visible_target))
                        name_variant_matches[source] += 1
                    pieces, layout = _split_markup(target_variant, variant_fields, source_font, target_spacing=LETTER_SPACING)
                    source_macros = [token for _, value in variant_fields for token in MACRO_RE.findall(value)]
                    target_macros = [token for piece in pieces for token in MACRO_RE.findall(piece)]
                    name_macro_stats['verified_macros'] += sum((token.startswith('#Name[') for token in source_macros))
                    if Counter(source_macros) != Counter(target_macros):
                        raise AssertionError(('control macro multiset changed', source_macros, target_macros, source))
                    source_name_order = [match.group(1) for token in source_macros for match in [NAME_RE.fullmatch(token)] if match]
                    target_name_order = [match.group(1) for token in target_macros for match in [NAME_RE.fullmatch(token)] if match]
                    source_color_order = [token for token in source_macros if token.startswith('#Color[')]
                    target_color_order = [token for token in target_macros if token.startswith('#Color[')]
                    if source_name_order != target_name_order or source_color_order != target_color_order:
                        raise AssertionError(('control token order changed', source_name_order, target_name_order, source_color_order, target_color_order, source))
                    metrics['physical_text_slots'] += len(pieces)
                    metrics['soft_line_reflowed_variants'] += layout['target_advance'] > MAX_LINE_ADVANCE
                    metrics['soft_line_slots_reflowed'] += len(pieces) > 1
                    metrics['native_soft_rows_added'] += layout['additional_soft_line_slots']
                    metrics['native_soft_rows_removed'] += layout['removed_soft_line_slots']
                    metrics['max_soft_line_slots'] = max(metrics['max_soft_line_slots'], len(pieces))
                    metrics['max_dialogue_line_advance'] = max(metrics['max_dialogue_line_advance'], layout['max_line_advance'])
                    metrics['source_slot_excess_groups'] += layout.get('source_slot_excess_advance', 0) > 0
                    metrics['source_slot_excess_advance'] += layout.get('source_slot_excess_advance', 0)
                    metrics['max_segment_source_advance'] = max(metrics['max_segment_source_advance'], max(layout.get('source_widths', [0]), default=0))
                    metrics['max_segment_target_advance'] = max(metrics['max_segment_target_advance'], max(layout.get('target_widths', [0]), default=0))
                    additional_count = len(pieces) - len(variant_fields)
                    insertion_point = None
                    if additional_count > 0:
                        if group['kind'] != 'scenario' or len(group['variants']) != 1:
                            raise AssertionError(('soft-row insertion needs an unambiguous scenario variant', archive, relative_script, group['kind'], len(group['variants']), source))
                        insertion_point = find_soft_line_insertion_point(source_blob, variant_fields, field_owners, command_shapes, reference_targets, text_op)
                        if insertion_point is None:
                            raise AssertionError(('no unaliased native text-command boundary for soft rows', archive, relative_script, source))
                    for field_index, (field, _) in enumerate(variant_fields):
                        piece_index = field_index
                        if insertion_point is not None and field_index > insertion_point[0]:
                            piece_index += additional_count
                        piece = pieces[piece_index] if piece_index < len(pieces) else ''
                        header_offset = field
                        old = file_targets.get(header_offset)
                        if old is not None and old != piece:
                            raise AssertionError(('conflicting writes to one story field', relative_script, hex(header_offset), old, piece))
                        file_targets[header_offset] = piece
                    if additional_count > 0:
                        insertion_index, template_owner, opcode = insertion_point
                        additional_pieces = pieces[insertion_index + 1:insertion_index + 1 + additional_count]
                        if len(additional_pieces) != additional_count:
                            raise AssertionError(('soft-row insertion did not preserve piece order', relative_script, insertion_index, len(pieces), len(variant_fields), additional_count))
                        for piece in additional_pieces:
                            virtual_field = -(len(file_additions) + 1)
                            file_targets[virtual_field] = piece
                            file_additions.append({'owner': template_owner, 'field': virtual_field, 'body_call': opcode})
            for command_offset, opcode, parameter_count, command_length, string_fields in records:
                if name_op is None or opcode != name_op:
                    continue
                for field_offset, raw in string_fields:
                    target = translate_nameplate(raw)
                    if target == raw:
                        continue
                    macro_before = MACRO_RE.findall(raw)
                    macro_after = MACRO_RE.findall(target)
                    if macro_before != macro_after:
                        raise AssertionError(('nameplate control codes changed', raw, target))
                    old = file_targets.get(field_offset)
                    if old is not None and old != target:
                        raise AssertionError(('nameplate conflicts with dialogue target', relative_script, hex(field_offset), old, target))
                    file_targets[field_offset] = target
                    name_text = clean_story_text(raw)
                    display_target = NAME_RE.sub(lambda match: _expanded_target_name_for_macro(int(match.group(1))), target)
                    nameplate_seen.setdefault(name_text, {'target': clean_story_text(display_target), 'template': target, 'count': 0, 'member': f'{archive}.cpk:{relative_script}', 'selector': f'0x{field_offset:x}'})
                    nameplate_seen[name_text]['count'] += 1
            if file_targets or file_additions:
                if file_additions:
                    patched, proof = rewrite_stcm_soft_lines(source_blob, file_targets, file_additions)
                else:
                    patched, proof = stcm_typed_rewrite.rewrite(source_blob, file_targets)
                    stcm_typed_rewrite.verify(source_blob, patched, file_targets)
                patched_commands, _ = stcm_typed_rewrite.layout(patched, generation=2)
                patched_unlock_signature = [(opcode, parameter_count, command_length) for opcode, parameter_count, command_length in patched_commands.values() if opcode in DICTIONARY_UNLOCK_OPS]
                if patched_unlock_signature != dictionary_unlock_signature:
                    raise AssertionError(('dictionary unlock command structure changed', relative_script, dictionary_unlock_signature, patched_unlock_signature))
                stats['dictionary_unlock_commands_preserved'] += len(dictionary_unlock_signature)
                output_path = PATCHED_SCRIPTS_DIR / archive / relative_script
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(patched)
                changed[archive][relative_script] = patched
                stats['modified_story_scripts'] += 1
                stats['rewritten_story_fields'] += sum((field >= 0 for field in file_targets))
                stats['script_commands'] += proof['commands']
                stats['typed_references'] += proof['references']
                stats['inserted_soft_lines'] += proof.get('inserted_soft_lines', 0)
            else:
                stats['unchanged_story_scripts'] += 1
                stats['dictionary_unlock_commands_preserved'] += len(dictionary_unlock_signature)
    stats['extractor_rows'] = len(extraction_rows)
    stats['extractor_exact'] = extraction_matches['sqlite.rengong.exact']
    stats['extractor_normalized'] = extraction_matches['sqlite.rengong.whitespace-normalized']
    stats['extractor_manual'] = extraction_matches['model-manual']
    stats['extractor_untranslated'] = extraction_matches['untranslated']
    stats['unique_nameplates'] = len(nameplate_seen)
    stats['nameplate_occurrences'] = sum((item['count'] for item in nameplate_seen.values()))
    stats['dynamic_name_macros_verified'] = name_macro_stats['verified_macros']
    stats['dynamic_name_macros_proportional_insertions'] = name_macro_stats['proportional_insertions']
    missing_flagged = [source for source in REQUIRED_STORY_TRANSLATIONS if not required_story_matches[source]]
    if missing_flagged:
        raise AssertionError(('flagged story translations were not written', missing_flagged))
    missing_name_variants = [source for source in L.NAME_VARIANT_TRANSLATIONS if not name_variant_matches[source]]
    if missing_name_variants:
        raise AssertionError(('flagged name-variant translations were not written', missing_name_variants))
    stats['flagged_story_translation_occurrences'] = dict(required_story_matches)
    stats['name_variant_translation_occurrences'] = dict(name_variant_matches)
    if extraction_matches['untranslated']:
        raise AssertionError(('story extraction has untranslated rows', sorted(unresolved_unique)[:20]))
    return (changed, stats, metrics, ledger, nameplate_seen, translated_lookup)

def patch_default_name(work):
    script_path = work / 's1' / 'SCRIPT' / 'init' / '0_init.DAT'
    original = script_path.read_bytes()
    targets = {415308: '片桐', 415408: '枫'}
    expected = {415308: '片桐', 415408: 'かえで'}
    for field, source_text_value in expected.items():
        kind, word_count, active, byte_length = struct.unpack_from('<4I', original, field)
        assert (kind, active) == (0, 1) and byte_length == word_count * 4
        payload = original[field + 16:field + 16 + byte_length].split(b'\x00', 1)[0].decode('utf-8')
        if payload != source_text_value:
            raise AssertionError(('default-name source mismatch', hex(field), payload, source_text_value))
    patched, proof = stcm_typed_rewrite.rewrite(original, targets)
    stcm_typed_rewrite.verify(original, patched, targets)
    output = PATCHED_SCRIPTS_DIR / 'STORY_01' / 'SCRIPT' / 'init' / '0_init.DAT'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(patched)
    return (output.relative_to(PATCHED_SCRIPTS_DIR / 'STORY_01').as_posix(), patched, proof)

def load_system_translation_rows(work):
    patches = {}
    ledger = []
    translated_texts = []
    stats = Counter()
    source_root = work / 'sys' / 'DATABASE'
    gstr_names = ('strGame.gstr', 'strKeyHelp.gstr', 'strNameEntry.gstr', 'strOption.gstr', 'strSystem.gstr')
    for filename in gstr_names:
        blob = (source_root / filename).read_bytes()
        parsed = gstl_native.read(blob)
        changes = {}
        for row in parsed['rows']:
            source = row['value']
            if not jp_text(source):
                continue
            if filename == 'strNameEntry.gstr' and row['key'] in KEYBOARD_KEYS:
                stats['retained_name_input_rows'] += 1
                continue
            target = L.translate_gstr(filename, row)
            if target is None:
                raise AssertionError(('untranslated GSTR row', filename, row['key'], source))
            changes[row['key']] = target
            if target != source:
                translated_texts.append(target)
                ledger.append(['', filename, row['key'], source, target, 'system/menu/name-entry display string', 'title-specific manual translation', 'format placeholders/control macros retained', 'translated'])
                stats['translated_gstr_rows'] += 1
            else:
                stats['retained_equivalent_gstr_rows'] += 1
        rewritten, changed = gstl_native.rewrite(blob, changes)
        if changed:
            patches[f'DATABASE/{filename}'] = rewritten
        stats[f'{filename}_rows'] = len(parsed['rows'])
        stats[f'{filename}_changed'] = len(changed)
    return (patches, ledger, translated_texts, stats)

def load_database_translation_rows(work):
    patches = {}
    ledger = []
    translated_texts = []
    stats = Counter()
    source_root = work / 'sys' / 'DATABASE'
    translation_tables = ('dbDictionary.gbin', 'dbDisciplineItem01.gbin', 'dbDisciplineItem02.gbin', 'dbDisciplineData01.gbin', 'dbDisciplineData02.gbin', 'dbRewardOpen.gbin', 'dbOptionVoice.gbin')
    for filename in translation_tables:
        blob = (source_root / filename).read_bytes()
        parsed = bws_gbnl.read(blob)
        changes = {}
        for value in parsed['values']:
            source = value['text']
            if not jp_text(source):
                continue
            target = L.translate_gbin(filename, value['row'], value['column'], source)
            if target is None:
                raise AssertionError(('untranslated GBNL field', filename, value['row'], value['column'], source))
            if filename == 'dbDictionary.gbin' and value['column'] == 24:
                line_lengths = [len(line) for line in target.split('#n')]
                if max(line_lengths, default=0) > L.GLOSSARY_MAX_LINE_CHARS:
                    raise AssertionError(('dictionary description line exceeds character cap', value['row'], max(line_lengths), target))
                source_target = L.GLOSSARY_DESCRIPTIONS.get(source)
                stats['dictionary_description_fields'] += 1
                stats['dictionary_description_fields_wrapped'] += target != source_target
                stats['dictionary_description_max_line_chars'] = max(stats['dictionary_description_max_line_chars'], max(line_lengths, default=0))
            changes[value['row'], value['column']] = target
            if target == source:
                if filename == 'dbDictionary.gbin' and value['column'] == 16:
                    stats['retained_dictionary_readings'] += 1
                continue
            translated_texts.append(target)
            ledger.append(['', filename, f"row={value['row']};column={value['column']}", source, target, 'visible database/display field', 'title-specific manual translation', 'GBNL row and field identity retained', 'translated'])
            stats['translated_gbin_fields'] += 1
        rewritten = bws_gbnl.rewrite(blob, changes)
        if rewritten != blob:
            patches[f'DATABASE/{filename}'] = rewritten
        stats[f'{filename}_values'] = len(parsed['values'])
        stats[f'{filename}_changed'] = sum((1 for value in parsed['values'] if (value['row'], value['column']) in changes and changes[value['row'], value['column']] != value['text']))
    dictionary = bws_gbnl.read((source_root / 'dbDictionary.gbin').read_bytes())
    stats['dictionary_rows'] = len({value['row'] for value in dictionary['values']})
    stats['dictionary_values'] = len(dictionary['values'])
    return (patches, ledger, translated_texts, stats)

def _required_chars(strings):
    characters = set()
    for text in strings:
        cleaned = TOKEN_RE.sub('', text)
        characters.update((char for char in cleaned if ord(char) >= 32))
    return characters

def _pad_uf_glyph_right(glyph_data, extra_width, transparent_index):
    width, height, pixels = glyph_data
    if extra_width <= 0:
        return glyph_data
    new_width = width + extra_width
    if new_width > 255:
        raise AssertionError(('FFU glyph advance exceeds byte width', width, extra_width))
    source_stride = (width + 7) // 8 * 4
    target_stride = (new_width + 7) // 8 * 4
    if len(pixels) != source_stride * height or target_stride < source_stride:
        raise AssertionError(('unexpected FFU glyph row data', width, height, len(pixels)))
    fill = transparent_index << 4 | transparent_index
    padding = bytes([fill]) * (target_stride - source_stride)
    output = b''.join((pixels[row * source_stride:(row + 1) * source_stride] + padding for row in range(height)))
    return (new_width, height, output)

def _outlined_dialogue_glyph(font, char, height, baseline, width, palette):
    left, top, right, bottom = font.getbbox(char, anchor='ls', stroke_width=DIALOGUE_OUTLINE_WIDTH + 1)
    baseline_min = -top
    baseline_max = height - bottom
    if baseline_min > baseline_max:
        raise AssertionError(('bold glyph and outline exceed FFU cell height', char, top, bottom, height))
    baseline = min(max(baseline, baseline_min), baseline_max)
    origin = max(0, -left)
    natural_width = max(1, origin + math.ceil(font.getlength(char)), origin + right)
    assert -baseline <= top and baseline + bottom <= height, (char, top, bottom, baseline, height)
    canvas_width = max(width, natural_width)
    x_offset = (canvas_width - natural_width) // 2
    fill_mask = Image.new('L', (canvas_width, height))
    outline_mask = Image.new('L', (canvas_width, height))
    fill_draw = ImageDraw.Draw(fill_mask)
    position = (x_offset + origin, baseline)
    fill_draw.text(position, char, font=font, fill=255, anchor='ls')
    fill_mask = fill_mask.filter(ImageFilter.MaxFilter(3))
    outline_mask = fill_mask.filter(ImageFilter.MaxFilter(DIALOGUE_OUTLINE_WIDTH * 2 + 1))
    colors = [tuple(palette[8 + 4 * index:12 + 4 * index]) for index in range(16)]
    transparent = palette[3]
    black_indices = [index for index, color in enumerate(colors) if color[:3] == (0, 0, 0) and color[3] > 0]
    white_indices = [index for index, color in enumerate(colors) if color[0] == color[1] == color[2] and color[3] == 255 and (color[0] > 0)]
    assert transparent < 16 and black_indices and white_indices, 'unexpected dialogue FFU palette'
    white_lookup = [min(white_indices, key=lambda index: abs(colors[index][0] - coverage)) for coverage in range(256)]
    black_lookup = [min(black_indices, key=lambda index: abs(colors[index][3] - coverage)) for coverage in range(256)]
    if canvas_width != width:
        crop_start = (canvas_width - width) // 2
        fill_mask = fill_mask.crop((crop_start, 0, crop_start + width, height))
        outline_mask = outline_mask.crop((crop_start, 0, crop_start + width, height))
    stride = (width + 7) // 8 * 8
    indices = bytearray(stride * height)
    fill_pixels = fill_mask.tobytes()
    outline_pixels = outline_mask.tobytes()
    for y in range(height):
        source_row = y * width
        target_row = y * stride
        for x in range(width):
            position = source_row + x
            fill_coverage = fill_pixels[position]
            outline_coverage = outline_pixels[position]
            if fill_coverage:
                indices[target_row + x] = white_lookup[fill_coverage]
            elif outline_coverage:
                indices[target_row + x] = black_lookup[outline_coverage]
            else:
                indices[target_row + x] = transparent
    packed = bytes((indices[index] << 4 | indices[index + 1] for index in range(0, len(indices), 2)))
    assert any(indices), hex(ord(char))
    return (width, height, packed)

def extend_uf_font(source_blob, font_path, characters, surface):
    original = bws_ffu_font.read_uf(source_blob)
    if bws_ffu_font.write_uf(original) != source_blob:
        raise AssertionError(('source FFU does not round-trip', surface))
    with TTFont(font_path) as ttf:
        cmap = ttf.getBestCmap()
    generated = bws_ffu_font.UF(original.header, original.prefix, original.footer, list(original.glyphs), dict(original.mapping))
    if surface == 'advfont.ffu':
        font_size, baseline, default_height, default_width = (DIALOGUE_FONT_SIZE, 65, 80, 80)
        spacing = LETTER_SPACING
    elif surface == 'sysfont.ffu':
        font_size, baseline, default_height, default_width = (28, 27, 33, 30)
        spacing = 0
    else:
        raise AssertionError(surface)
    renderer = ImageFont.truetype(str(font_path), font_size)
    added = 0
    replaced = 0
    spaced_blank_glyphs = 0
    for char in sorted(characters, key=ord):
        if ord(char) < 32:
            continue
        if ord(char) not in cmap:
            raise AssertionError(('required glyph missing from LXGW WenKai', surface, char, hex(ord(char))))
        key = bws_ffu_font.utf8key(char)
        old_index = generated.mapping.get(key)
        if char.isspace():
            if spacing and old_index is not None:
                generated.glyphs[old_index] = _pad_uf_glyph_right(generated.glyphs[old_index], spacing, generated.prefix[3])
                spaced_blank_glyphs += 1
            continue
        if old_index is None:
            glyph_width = default_width
            glyph_height = default_height
            old_index = len(generated.glyphs)
            generated.mapping[key] = old_index
            generated.glyphs.append((glyph_width, glyph_height, b''))
            added += 1
        else:
            glyph_width, glyph_height, _ = generated.glyphs[old_index]
            replaced += 1
        if surface == 'advfont.ffu':
            new_glyph = _outlined_dialogue_glyph(renderer, char, glyph_height, baseline, glyph_width, generated.prefix)
        else:
            new_glyph = bws_ffu_font.glyph(renderer, char, glyph_height, baseline, palette=generated.prefix, advance_width=glyph_width)
        new_glyph = _pad_uf_glyph_right(new_glyph, spacing, generated.prefix[3])
        generated.glyphs[old_index] = new_glyph
    packed = bws_ffu_font.write_uf(generated)
    readback = bws_ffu_font.read_uf(packed)
    if readback.mapping != generated.mapping or readback.glyphs != generated.glyphs:
        raise AssertionError(('FFU glyph readback mismatch', surface))
    if bws_ffu_font.write_uf(readback) != packed:
        raise AssertionError(('FFU output does not round-trip', surface))
    for char in characters:
        if ord(char) >= 32 and bws_ffu_font.utf8key(char) not in readback.mapping:
            raise AssertionError(('required glyph unmapped after rebuild', surface, char))
    return (packed, {'source_glyphs': len(original.glyphs), 'output_glyphs': len(readback.glyphs), 'added_glyphs': added, 'replaced_glyphs': replaced, 'spaced_blank_glyphs': spaced_blank_glyphs, 'required_characters': len(characters), 'height': default_height, 'font_size': font_size, 'baseline': baseline, 'outline_width': DIALOGUE_OUTLINE_WIDTH if surface == 'advfont.ffu' else 0, 'fill_bold_radius_px': 1 if surface == 'advfont.ffu' else 0, 'dialogue_effect': 'runtime black fill with unchanged 2px white outline; atlas tone assignments inverted after v0.2.2 screenshot' if surface == 'advfont.ffu' else 'native system-font palette retained', 'advance_extra_units': spacing, 'spacing_method': 'transparent right-padding after centered glyph rendering' if spacing else 'unchanged', 'mapping_encoding': 'UTF-8 codepoint packed into the FFU key', 'round_trip': True})

def read_uf_with_variable_glyph_payloads(source_blob):
    endian = bws_ffu_font.byte_order(source_blob)
    range_count, = struct.unpack_from(endian + 'H', source_blob, 2)
    glyph_count, = struct.unpack_from(endian + 'I', source_blob, 4)
    end, ranges, table, pixels = struct.unpack_from(endian + '4I', source_blob, 16)
    if not bws_ffu_font.filesafe(32, ranges, table, pixels, end, len(source_blob)):
        raise AssertionError('invalid variable-payload FFU offsets')
    if (table - ranges) % 12 or pixels != table + glyph_count * 8:
        raise AssertionError('invalid variable-payload FFU tables')
    if range_count != (table - ranges) // 12:
        raise AssertionError(('variable-payload FFU range-count mismatch', range_count, (table - ranges) // 12))
    glyphs = []
    last_offset = 0
    for glyph_index in range(glyph_count):
        width, height, length, offset = struct.unpack_from(endian + 'BBHI', source_blob, table + glyph_index * 8)
        if offset != last_offset or offset + length > end - pixels:
            raise AssertionError(('invalid variable-payload FFU glyph span', glyph_index, offset, length, last_offset))
        glyphs.append((width, height, source_blob[pixels + offset:pixels + offset + length]))
        last_offset += length
    if last_offset != end - pixels:
        raise AssertionError(('variable-payload FFU pixel span mismatch', last_offset, end - pixels))
    mapping = {}
    prior_stop = 0
    for position in range(ranges, table, 12):
        start, stop, first = struct.unpack_from(endian + '3I', source_blob, position)
        if not prior_stop <= start < stop or first + stop - start > glyph_count:
            raise AssertionError(('invalid variable-payload FFU range', start, stop, first))
        prior_stop = stop
        mapping.update(((code, first + code - start) for code in range(start, stop)))
    if set(mapping.values()) != set(range(glyph_count)):
        raise AssertionError('variable-payload FFU glyph map is incomplete')
    return bws_ffu_font.UF(source_blob[:32], source_blob[32:ranges], source_blob[end:], glyphs, mapping)

def _outlined_normal_glyph(font, char, height, baseline, width, palette):
    left, top, right, bottom = font.getbbox(char, anchor='ls', stroke_width=DIALOGUE_OUTLINE_WIDTH + 1)
    baseline_min = -top
    baseline_max = height - bottom
    if baseline_min > baseline_max:
        raise AssertionError(('bold glyph and outline exceed font_Normal cell height', char, top, bottom, height))
    baseline = min(max(baseline, baseline_min), baseline_max)
    origin = max(0, -left)
    natural_width = max(1, origin + math.ceil(font.getlength(char)), origin + right)
    canvas_width = max(width, natural_width)
    x_offset = (canvas_width - natural_width) // 2
    fill_mask = Image.new('L', (canvas_width, height))
    fill_draw = ImageDraw.Draw(fill_mask)
    fill_draw.text((x_offset + origin, baseline), char, font=font, fill=255, anchor='ls')
    fill_mask = fill_mask.filter(ImageFilter.MaxFilter(3))
    outline_mask = fill_mask.filter(ImageFilter.MaxFilter(DIALOGUE_OUTLINE_WIDTH * 2 + 1))
    colors = [tuple(palette[8 + 4 * index:12 + 4 * index]) for index in range(16)]
    transparent = palette[3]
    black_indices = [index for index, color in enumerate(colors) if color[:3] == (0, 0, 0) and color[3] > 0]
    white_indices = [index for index, color in enumerate(colors) if color[0] == color[1] == color[2] and color[3] == 255 and (color[0] > 0)]
    assert transparent < 16 and black_indices and white_indices, 'unexpected font_Normal palette'
    black_lookup = [min(black_indices, key=lambda index: abs(colors[index][3] - coverage)) for coverage in range(256)]
    white_lookup = [min(white_indices, key=lambda index: abs(colors[index][0] - coverage)) for coverage in range(256)]
    if canvas_width != width:
        crop_start = (canvas_width - width) // 2
        fill_mask = fill_mask.crop((crop_start, 0, crop_start + width, height))
        outline_mask = outline_mask.crop((crop_start, 0, crop_start + width, height))
    stride = (width + 7) // 8 * 8
    indices = bytearray(stride * height)
    fill_pixels = fill_mask.tobytes()
    outline_pixels = outline_mask.tobytes()
    for y in range(height):
        source_row = y * width
        target_row = y * stride
        for x in range(width):
            position = source_row + x
            fill_coverage = fill_pixels[position]
            outline_coverage = outline_pixels[position]
            if fill_coverage:
                indices[target_row + x] = white_lookup[fill_coverage]
            elif outline_coverage:
                indices[target_row + x] = black_lookup[outline_coverage]
            else:
                indices[target_row + x] = transparent
    packed = bytes((indices[index] << 4 | indices[index + 1] for index in range(0, len(indices), 2)))
    assert any(indices), hex(ord(char))
    return (width, height, packed)

def extend_normal_uf_font(source_blob, font_path, characters):
    original = read_uf_with_variable_glyph_payloads(source_blob)
    if bws_ffu_font.write_uf(original) != source_blob:
        raise AssertionError('source font_Normal.ffu does not round-trip')
    with TTFont(font_path) as ttf:
        cmap = ttf.getBestCmap()
    generated = bws_ffu_font.UF(original.header, original.prefix, original.footer, list(original.glyphs), dict(original.mapping))
    font_size, baseline, default_height, default_width = (64, 66, 75, 72)
    renderer = ImageFont.truetype(str(font_path), font_size)
    added = 0
    replaced = 0
    retained_nonstandard = 0
    for char in sorted(characters, key=ord):
        if ord(char) < 32 or char.isspace():
            continue
        if ord(char) not in cmap:
            raise AssertionError(('required glyph missing from LXGW WenKai', 'font_Normal.ffu', char, hex(ord(char))))
        key = bws_ffu_font.utf8key(char)
        glyph_index = generated.mapping.get(key)
        if glyph_index is None:
            glyph_width = default_width
            glyph_height = default_height
            glyph_index = len(generated.glyphs)
            generated.mapping[key] = glyph_index
            generated.glyphs.append((glyph_width, glyph_height, b''))
            added += 1
        else:
            glyph_width, glyph_height, old_pixels = generated.glyphs[glyph_index]
            expected_size = (glyph_width + 7) // 8 * 4 * glyph_height
            if len(old_pixels) != expected_size:
                retained_nonstandard += 1
                continue
            replaced += 1
        new_glyph = _outlined_normal_glyph(renderer, char, glyph_height, baseline, glyph_width, generated.prefix)
        generated.glyphs[glyph_index] = new_glyph
    packed = bws_ffu_font.write_uf(generated)
    readback = read_uf_with_variable_glyph_payloads(packed)
    if readback.mapping != generated.mapping or readback.glyphs != generated.glyphs:
        raise AssertionError(('font_Normal.ffu glyph readback mismatch',))
    if bws_ffu_font.write_uf(readback) != packed:
        raise AssertionError('font_Normal.ffu output does not round-trip')
    missing = [char for char in characters if not char.isspace() and bws_ffu_font.utf8key(char) not in readback.mapping]
    if missing:
        raise AssertionError(('required glyph unmapped after font_Normal rebuild', missing[:30]))
    return (packed, {'source_glyphs': len(original.glyphs), 'output_glyphs': len(readback.glyphs), 'added_glyphs': added, 'replaced_glyphs': replaced, 'retained_nonstandard_glyphs': retained_nonstandard, 'required_characters': len(characters), 'height': default_height, 'font_size': font_size, 'baseline': baseline, 'outline_width_px': DIALOGUE_OUTLINE_WIDTH, 'fill_bold_radius_px': 1, 'glyph_effect': 'runtime black fill with 2px white outline; atlas tone assignments inverted after v0.2.2 screenshot', 'advance_extra_units': 0, 'mapping_encoding': 'UTF-8 codepoint packed into the FFU key', 'variable_glyph_payloads_preserved': True, 'round_trip': True})

def build_fonts(work, story_texts, ui_texts, database_texts):
    shared_font = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
    if not shared_font.is_file():
        raise FileNotFoundError(shared_font)
    source_root = work / 'sys' / 'WINDOW' / 'FONT'
    replacements = {}
    metadata = {'family': 'LXGW WenKai', 'font_sha256': sha256_file(shared_font), 'surfaces': {}}
    system_characters = _required_chars(ui_texts + database_texts + ['片桐枫'])
    system_characters.add('阪')
    surface_inputs = {'advfont.ffu': _required_chars(story_texts + ['片桐枫']), 'sysfont.ffu': set(system_characters)}
    for filename, required in surface_inputs.items():
        source_blob = (source_root / filename).read_bytes()
        packed, details = extend_uf_font(source_blob, shared_font, required, filename)
        if packed != source_blob:
            replacements[f'WINDOW/FONT/{filename}'] = packed
        metadata['surfaces'][filename] = details
        if filename == 'sysfont.ffu':
            metadata['surfaces'][filename]['retained_default_name_font_checked'] = True
    normal_filename = 'font_Normal.ffu'
    normal_source = (source_root / normal_filename).read_bytes()
    normal_packed, normal_details = extend_normal_uf_font(normal_source, shared_font, system_characters)
    if normal_packed != normal_source:
        replacements[f'WINDOW/FONT/{normal_filename}'] = normal_packed
    metadata['surfaces'][normal_filename] = normal_details
    return (replacements, metadata)

def validate_flagged_font_replacements(work, font_patches):
    source_root = work / 'sys' / 'WINDOW' / 'FONT'
    proof = {}
    for filename in ('advfont.ffu', 'sysfont.ffu', 'font_Normal.ffu'):
        member = f'WINDOW/FONT/{filename}'
        if member not in font_patches:
            raise AssertionError(('flagged font surface was not patched', filename))
        source_blob = (source_root / filename).read_bytes()
        source_font = read_uf_with_variable_glyph_payloads(source_blob) if filename == 'font_Normal.ffu' else bws_ffu_font.read_uf(source_blob)
        output_blob = font_patches[member]
        output_font = read_uf_with_variable_glyph_payloads(output_blob) if filename == 'font_Normal.ffu' else bws_ffu_font.read_uf(output_blob)
        for char in ('队',) if filename == 'advfont.ffu' else ('阪', '队'):
            key = bws_ffu_font.utf8key(char)
            output_index = output_font.mapping.get(key)
            if output_index is None:
                raise AssertionError(('flagged font glyph missing after patch', filename, char))
            source_index = source_font.mapping.get(key)
            if source_index is not None and source_font.glyphs[source_index] == output_font.glyphs[output_index]:
                raise AssertionError(('flagged font glyph was not replaced', filename, char))
            proof[f'{filename}:{char}'] = 'replaced' if source_index is not None else 'added'
            if filename in ('advfont.ffu', 'font_Normal.ffu'):
                colors = [tuple(output_font.prefix[8 + 4 * index:12 + 4 * index]) for index in range(16)]
                black_indices = {index for index, color in enumerate(colors) if color[:3] == (0, 0, 0) and color[3] > 0}
                white_indices = {index for index, color in enumerate(colors) if color[0] == color[1] == color[2] and color[3] == 255 and (color[0] > 0)}
                pixels = output_font.glyphs[output_index][2]
                pixel_indices = {index for byte in pixels for index in (byte >> 4, byte & 15)}
                if not pixel_indices & black_indices or not pixel_indices & white_indices:
                    raise AssertionError(('black-fill/white-outline palette indices missing', filename, char))
                proof[f'{filename}:{char}:style'] = 'runtime black fill with white outline via inverted atlas tone mapping'
    return proof

def repack_mode2(source_path, target_path, replacements):
    source_path = Path(source_path)
    target_path = Path(target_path)
    if target_path.exists():
        raise FileExistsError(target_path)
    source_blob = source_path.read_bytes()
    archive = CPK(str(source_path))
    header = archive.hdr
    try:
        if header.get('CpkMode') != 2 or header.get('Align') != 2048:
            raise AssertionError(('unexpected CPK variant', source_path.name, header.get('CpkMode'), header.get('Align')))
        if any((header.get(key, 0) for key in ('HtocOffset', 'HgtocOffset', 'GtocOffset'))):
            raise AssertionError(('unexpected secondary CPK table', source_path.name))
        if header.get('ItocOffset', 0):
            itoc_offset = header['ItocOffset']
            itoc_size = header.get('ItocSize', 0)
            if itoc_offset < header.get('TocOffset', 0) or itoc_offset + itoc_size > header.get('ContentOffset', 0):
                raise AssertionError(('unexpected ITOC span', source_path.name, itoc_offset, itoc_size, header.get('TocOffset', 0), header.get('ContentOffset', 0)))
        if header.get('EnableTocCrc', 0) or header.get('EnableFileCrc', 0):
            raise AssertionError(('signed CPK checksums require title-specific recomputation', source_path.name))
        if len(archive.entries) != len(archive.toc.rows) or header['Files'] != len(archive.entries):
            raise AssertionError(('CPK entry count mismatch', source_path.name))
        toc_offset = header['TocOffset']
        content_offset = header['ContentOffset']
        old_etoc = header['EtocOffset']
        if toc_offset >= content_offset or content_offset + header['ContentSize'] != old_etoc:
            raise AssertionError(('unexpected CPK table/content order', source_path.name))
        toc_payload_size = struct.unpack_from('<Q', source_blob, toc_offset + 8)[0]
        if header['TocSize'] != toc_payload_size + 16 or toc_offset + header['TocSize'] > content_offset:
            raise AssertionError(('invalid CPK TOC span', source_path.name))
        names = [entry['name'] for entry in archive.entries]
        if len(names) != len(set(names)) or not set(replacements) <= set(names):
            raise AssertionError(('duplicate/missing replacement member', source_path.name))
        if any((entry['offset'] != toc_offset + row['FileOffset'] for entry, row in zip(archive.entries, archive.toc.rows))):
            raise AssertionError(('Mode 2 file-offset basis mismatch', source_path.name))
        prefix = bytearray(source_blob[:content_offset])
        has_crc_field = bool(archive.toc.rows and 'CRC' in archive.toc.rows[0])
        cursor = content_offset
        row_updates = {}
        packed_members = {}
        plain_sizes = {}
        total_plain = 0
        total_packed = 0
        ordered_indices = sorted(range(len(archive.entries)), key=lambda index: archive.entries[index]['offset'])
        for index in ordered_indices:
            entry = archive.entries[index]
            row = archive.toc.rows[index]
            member_name = entry['name']
            replacement = replacements.get(member_name)
            if replacement is not None:
                packed = replacement
                plain_size = len(replacement)
            else:
                packed = source_blob[entry['offset']:entry['offset'] + entry['FileSize']]
                plain_size = entry['ExtractSize']
            if len(packed) > 4294967295 or plain_size > 4294967295:
                raise AssertionError(('member exceeds CPK field width', member_name, len(packed), plain_size))
            fields = {'FileOffset': cursor - toc_offset, 'FileSize': len(packed), 'ExtractSize': plain_size}
            if has_crc_field:
                fields['CRC'] = 0 if replacement is not None else row['CRC']
            row_updates[index] = fields
            packed_members[member_name] = packed
            plain_sizes[member_name] = plain_size
            total_packed += len(packed)
            total_plain += plain_size
            cursor += len(packed)
            cursor += -len(packed) % header['Align']
        header_updates = {'ContentSize': cursor - content_offset, 'EtocOffset': cursor, 'EnabledPackedSize': 2 * total_plain, 'EnabledDataSize': total_plain + total_packed}
        header_size = struct.unpack_from('<Q', source_blob, 8)[0]
        prefix[16:16 + header_size] = patch_utf(source_blob[16:16 + header_size], {0: header_updates})
        prefix[toc_offset + 16:toc_offset + 16 + toc_payload_size] = patch_utf(source_blob[toc_offset + 16:toc_offset + 16 + toc_payload_size], row_updates)
        with target_path.open('xb') as output:
            output.write(prefix)
            for index in ordered_indices:
                entry = archive.entries[index]
                member_name = entry['name']
                packed = packed_members[member_name]
                if output.tell() != toc_offset + row_updates[index]['FileOffset']:
                    raise AssertionError(('CPK output cursor mismatch', source_path.name, member_name, output.tell()))
                output.write(packed)
                output.write(b'\x00' * (-len(packed) % header['Align']))
            if output.tell() != cursor:
                raise AssertionError(('CPK content end mismatch', source_path.name, output.tell(), cursor))
            output.write(source_blob[old_etoc:])
    finally:
        archive.f.close()
    original = CPK(str(source_path))
    rebuilt = CPK(str(target_path))
    try:
        if [entry['name'] for entry in original.entries] != [entry['name'] for entry in rebuilt.entries]:
            raise AssertionError(('CPK member order changed', source_path.name))
        for key, value in header_updates.items():
            if rebuilt.hdr.get(key) != value:
                raise AssertionError(('CPK header readback mismatch', source_path.name, key, value, rebuilt.hdr.get(key)))
        if len(original.entries) != len(rebuilt.entries):
            raise AssertionError(('CPK entry readback count mismatch', source_path.name))
        if original.hdr.get('ItocOffset') != rebuilt.hdr.get('ItocOffset') or original.hdr.get('ItocSize') != rebuilt.hdr.get('ItocSize'):
            raise AssertionError(('CPK ITOC location changed', source_path.name))
        if hasattr(original, 'itoc') and getattr(original, 'itoc').rows != getattr(rebuilt, 'itoc').rows:
            raise AssertionError(('CPK ITOC ID/index map changed', source_path.name))
        if header.get('ItocOffset') and source_blob[header['ItocOffset']:header['ItocOffset'] + header['ItocSize']] != target_path.read_bytes()[header['ItocOffset']:header['ItocOffset'] + header['ItocSize']]:
            raise AssertionError(('CPK ITOC bytes changed', source_path.name))
        changed_count = 0
        for old_entry, new_entry in zip(original.entries, rebuilt.entries):
            member_name = old_entry['name']
            if new_entry['offset'] % header['Align']:
                raise AssertionError(('unaligned CPK member', source_path.name, member_name))
            if member_name in replacements:
                if new_entry['FileSize'] != new_entry['ExtractSize'] or new_entry['ExtractSize'] != len(replacements[member_name]):
                    raise AssertionError(('replacement sizes disagree', source_path.name, member_name))
                if rebuilt.raw(new_entry) != replacements[member_name]:
                    raise AssertionError(('replacement raw bytes differ', source_path.name, member_name))
                changed_count += 1
            else:
                old_packed = source_blob[old_entry['offset']:old_entry['offset'] + old_entry['FileSize']]
                new_packed = rebuilt._read(new_entry['offset'], new_entry['FileSize'])
                if old_packed != new_packed or old_entry['ExtractSize'] != new_entry['ExtractSize']:
                    raise AssertionError(('untouched packed member changed', source_path.name, member_name))
        tail_start = header_updates['EtocOffset']
        old_tail = source_blob[header['EtocOffset']:]
        new_tail = target_path.read_bytes()[tail_start:]
        if old_tail != new_tail:
            raise AssertionError(('CPK tail data changed', source_path.name))
    finally:
        original.f.close()
        rebuilt.f.close()
    return {'source_sha256': sha256_bytes(source_blob), 'output_sha256': sha256_file(target_path), 'output_bytes': target_path.stat().st_size, 'members': len(names), 'updated': changed_count, 'unchanged_packed_members': len(names) - changed_count, 'mode': 2, 'itoc_preserved': header.get('ItocOffset', 0) != 0, 'itoc_rows': len(getattr(archive, 'itoc', ()).rows) if hasattr(archive, 'itoc') else 0, 'cpk_crc_flags': 0, 'header': header_updates}

def make_ips(records):
    patch = bytearray(b'PATCH')
    previous_end = 0
    for offset, payload in sorted(records.items()):
        if offset < previous_end or offset < 0 or offset >= 16777216 or (not payload) or (len(payload) > 65535):
            raise AssertionError(('invalid IPS record', offset, len(payload), previous_end))
        patch.extend(offset.to_bytes(3, 'big'))
        patch.extend(len(payload).to_bytes(2, 'big'))
        patch.extend(payload)
        previous_end = offset + len(payload)
    patch.extend(b'EOF')
    return bytes(patch)

def apply_ips(source, patch):
    if not patch.startswith(b'PATCH') or not patch.endswith(b'EOF'):
        raise AssertionError('invalid IPS framing')
    output = bytearray(source)
    cursor = 5
    previous_end = 0
    while cursor < len(patch) - 3:
        offset = int.from_bytes(patch[cursor:cursor + 3], 'big')
        length = int.from_bytes(patch[cursor + 3:cursor + 5], 'big')
        cursor += 5
        if offset < previous_end or not length or offset + length > len(output) or (cursor + length > len(patch) - 3):
            raise AssertionError(('invalid IPS span', offset, length, len(output)))
        output[offset:offset + length] = patch[cursor:cursor + length]
        cursor += length
        previous_end = offset + length
    if cursor != len(patch) - 3:
        raise AssertionError(('IPS record cursor mismatch', cursor, len(patch)))
    return bytes(output)

def decompress_lz4_with_map(source, uncompressed_size, source_offset):
    output = bytearray()
    raw_map = []
    cursor = 0
    while cursor < len(source):
        token = source[cursor]
        cursor += 1
        literal_length = token >> 4
        if literal_length == 15:
            while cursor < len(source):
                value = source[cursor]
                cursor += 1
                literal_length += value
                if value != 255:
                    break
        available = min(literal_length, len(source) - cursor)
        output.extend(source[cursor:cursor + available])
        raw_map.extend((source_offset + index for index in range(cursor, cursor + available)))
        cursor += literal_length
        if len(output) >= uncompressed_size or cursor + 2 > len(source):
            break
        distance = source[cursor] | source[cursor + 1] << 8
        cursor += 2
        match_length = token & 15
        if match_length == 15:
            while cursor < len(source):
                value = source[cursor]
                cursor += 1
                match_length += value
                if value != 255:
                    break
        match_length += 4
        match_start = len(output) - distance
        if distance <= 0 or match_start < 0:
            raise AssertionError(('invalid LZ4 back-reference', distance, len(output)))
        for index in range(match_length):
            output.append(output[match_start + index])
            raw_map.append(raw_map[match_start + index])
        if len(output) > uncompressed_size:
            del output[uncompressed_size:]
            del raw_map[uncompressed_size:]
            break
    return (bytes(output), raw_map)

def flatten_nso(nso):
    flags = struct.unpack_from('<I', nso, 12)[0]
    segments = []
    for segment_index, (file_offset_pos, memory_offset_pos, size_pos, compressed_size_pos) in enumerate(((16, 20, 24, 96), (32, 36, 40, 100), (48, 52, 56, 104))):
        file_offset, memory_offset, size = struct.unpack_from('<III', nso, file_offset_pos)
        compressed_size, = struct.unpack_from('<I', nso, compressed_size_pos)
        if not size:
            continue
        compressed = bool(flags >> segment_index & 1)
        segment = nso[file_offset:file_offset + (compressed_size if compressed else size)]
        if compressed:
            segment = nso_x.lz4_block(segment, size)
        if len(segment) != size:
            raise AssertionError(('NSO segment size mismatch', segment_index, size, len(segment)))
        segments.append((memory_offset, segment))
    base = min((memory_offset for memory_offset, _ in segments))
    output = bytearray()
    for memory_offset, segment in segments:
        gap = memory_offset - base - len(output)
        if gap < 0:
            raise AssertionError(('overlapping NSO memory segments', memory_offset, len(output)))
        output.extend(b'\x00' * gap)
        output.extend(segment)
    return bytes(output)

def build_native_save_label_patch(work):
    source_path = work / 'exefs' / 'main'
    nso = source_path.read_bytes()
    build_id = nso[64:96].hex()
    if build_id.lower() != BUILD_ID.lower():
        raise AssertionError(('NSO Build ID mismatch', build_id, BUILD_ID))
    flat = flatten_nso(nso)
    recorded_flat = work / 'main.flat'
    if recorded_flat.is_file() and recorded_flat.read_bytes() != flat:
        raise AssertionError('recorded flattened NSO differs from current source')
    source_text_value = '新しいセーブデータ'
    target_text_value = '新建存档数据'
    source_bytes = source_text_value.encode('utf-8')
    target_bytes = target_text_value.encode('utf-8')
    if len(target_bytes) >= len(source_bytes):
        raise AssertionError(('native translation does not fit source string', len(source_bytes), len(target_bytes)))
    flat_offset = flat.find(source_bytes)
    if flat_offset < 0 or flat.find(source_bytes, flat_offset + 1) >= 0:
        raise AssertionError(('native save label occurrence count', flat_offset))
    if flat[flat_offset + len(source_bytes):flat_offset + len(source_bytes) + 1] != b'\x00':
        raise AssertionError(('native save label is not a C string', hex(flat_offset)))
    text_size = struct.unpack_from('<I', nso, 24)[0]
    references = {pc: target for pc, target in a64_refs.refs(flat, text_size).items() if target == flat_offset}
    if not references:
        raise AssertionError(('native save label lacks direct code reference', hex(flat_offset)))
    flags = struct.unpack_from('<I', nso, 12)[0]
    ro_file, ro_mem, ro_size = struct.unpack_from('<III', nso, 32)
    ro_compressed_size, = struct.unpack_from('<I', nso, 100)
    ro_compressed = bool(flags >> 1 & 1)
    source_segment = nso[ro_file:ro_file + (ro_compressed_size if ro_compressed else ro_size)]
    if ro_compressed:
        ro_data, raw_map = decompress_lz4_with_map(source_segment, ro_size, ro_file)
    else:
        ro_data = source_segment
        raw_map = list(range(ro_file, ro_file + len(source_segment)))
    flat_base = min((struct.unpack_from('<I', nso, offset)[0] for offset in (20, 36, 52)))
    ro_flat_offset = ro_mem - flat_base
    segment_offset = flat_offset - ro_flat_offset
    if segment_offset < 0 or ro_data[segment_offset:segment_offset + len(source_bytes)] != source_bytes:
        raise AssertionError(('native save label not in expected NSO rodata', hex(segment_offset)))
    if len(raw_map) <= segment_offset + len(source_bytes):
        raise AssertionError(('native save label raw map is truncated', len(raw_map), hex(segment_offset)))
    payload = target_bytes + b'\x00' * (len(source_bytes) - len(target_bytes))
    raw_edits = {}
    for raw_offset, value in zip(raw_map[segment_offset:segment_offset + len(source_bytes)], payload):
        if raw_offset in raw_edits and raw_edits[raw_offset] != value:
            raise AssertionError(('native string LZ4 alias conflict', raw_offset, raw_edits[raw_offset], value))
        raw_edits[raw_offset] = value
    records = {}
    sorted_offsets = sorted(raw_edits)
    start = sorted_offsets[0]
    current = bytearray([raw_edits[start]])
    for offset in sorted_offsets[1:]:
        if offset == start + len(current):
            current.append(raw_edits[offset])
        else:
            records[start] = bytes(current)
            start = offset
            current = bytearray([raw_edits[offset]])
    records[start] = bytes(current)
    ips = make_ips(records)
    patched_nso = apply_ips(nso, ips)
    if patched_nso[64:96] != nso[64:96] or len(patched_nso) != len(nso):
        raise AssertionError('native IPS changed NSO identity or file size')
    segment_after = patched_nso[ro_file:ro_file + (ro_compressed_size if ro_compressed else ro_size)]
    flat_after_ro = nso_x.lz4_block(segment_after, ro_size) if ro_compressed else segment_after
    if flat_after_ro[segment_offset:segment_offset + len(source_bytes) + 1] != payload + b'\x00':
        raise AssertionError(('native save label decompression readback mismatch', hex(segment_offset)))
    if flat_after_ro[:segment_offset] != ro_data[:segment_offset] or flat_after_ro[segment_offset + len(source_bytes):] != ro_data[segment_offset + len(source_bytes):]:
        raise AssertionError('native ExeFS patch changed unrelated decompressed rodata')
    return (ips, {'source': source_text_value, 'translation': target_text_value, 'flat_offset': flat_offset, 'raw_nso_offsets': sorted(raw_edits), 'ips_record_offsets': [hex(offset) for offset in sorted(records)], 'ips_sha256': sha256_bytes(ips), 'ips_bytes': len(ips), 'source_main_sha256': sha256_bytes(nso), 'patched_main_sha256': sha256_bytes(patched_nso), 'direct_code_references': [hex(pc) for pc in sorted(references)], 'reference_context': 'A referenced AArch64 ADRP/ADD pair supplies this label to the save-slot rendering path.', 'lz4_literal_mapping_verified': True, 'source_capacity_bytes': len(source_bytes), 'translation_bytes': len(target_bytes), 'runtime_tested': False}, ['', 'ExeFS/main', ';'.join((hex(offset) for offset in sorted(raw_edits))), source_text_value, target_text_value, 'native save-slot label', 'current-model direct translation', 'Build-ID-specific IPS; string stays within original C-string allocation', 'manual-translation'])

def cpk_entry_map(path):
    archive = CPK(str(path))
    try:
        return {entry['name']: entry for entry in archive.entries}
    finally:
        archive.f.close()

def read_cpk_member(path, member):
    archive = CPK(str(path))
    try:
        entries = [entry for entry in archive.entries if entry['name'] == member]
        if len(entries) != 1:
            raise AssertionError(('expected one CPK member', path, member, len(entries)))
        return archive.raw(entries[0])
    finally:
        archive.f.close()

def validate_flagged_dictionary_patch(database_patches):
    member = 'DATABASE/dbDictionary.gbin'
    if member not in database_patches:
        raise AssertionError(('flagged dictionary member was not patched', member))
    values = bws_gbnl.read(database_patches[member])['values']
    proof = {}
    for selector, expected in REQUIRED_DICTIONARY_TRANSLATIONS.items():
        matches = [value for value in values if (value['row'], value['column']) == selector]
        if len(matches) != 1 or matches[0]['text'] != expected:
            actual = [value['text'] for value in matches]
            raise AssertionError(('flagged dictionary translation mismatch', selector, expected, actual))
        proof[f'row={selector[0]};column={selector[1]}'] = matches[0]['text']
    description_lines = [len(line) for value in values if value['column'] == 24 for line in value['text'].split('#n')]
    if max(description_lines, default=0) > L.GLOSSARY_MAX_LINE_CHARS:
        raise AssertionError(('dictionary description exceeds line character limit', L.GLOSSARY_MAX_LINE_CHARS, max(description_lines)))
    proof['max_description_line_chars'] = max(description_lines, default=0)
    proof['description_line_char_limit'] = L.GLOSSARY_MAX_LINE_CHARS
    return proof

def validate_packaged_system(source_cpk, packaged_cpk, gstr_files, gbin_files):
    proof = Counter()
    for filename in gstr_files:
        source_rows = gstl_native.read(read_cpk_member(source_cpk, f'DATABASE/{filename}'))['rows']
        output_rows = gstl_native.read(read_cpk_member(packaged_cpk, f'DATABASE/{filename}'))['rows']
        if [row['key'] for row in source_rows] != [row['key'] for row in output_rows]:
            raise AssertionError(('GSTR key order changed', filename))
        for source_row, output_row in zip(source_rows, output_rows):
            source = source_row['value']
            if not jp_text(source):
                expected = source
            elif filename == 'strNameEntry.gstr' and source_row['key'] in KEYBOARD_KEYS:
                expected = source
            else:
                expected = L.translate_gstr(filename, source_row)
                if expected is None:
                    raise AssertionError(('GSTR translation missing during readback', filename, source_row['key'], source))
            if output_row['value'] != expected:
                raise AssertionError(('GSTR packaged value mismatch', filename, source_row['key'], expected, output_row['value']))
            proof['gstr_rows_checked'] += 1
    for filename in gbin_files:
        source_values = bws_gbnl.read(read_cpk_member(source_cpk, f'DATABASE/{filename}'))['values']
        output_values = bws_gbnl.read(read_cpk_member(packaged_cpk, f'DATABASE/{filename}'))['values']
        source_keys = [(value['row'], value['column']) for value in source_values]
        output_keys = [(value['row'], value['column']) for value in output_values]
        if source_keys != output_keys:
            raise AssertionError(('GBNL field order/identity changed', filename))
        for source_value, output_value in zip(source_values, output_values):
            source = source_value['text']
            expected = source
            if jp_text(source):
                target = L.translate_gbin(filename, source_value['row'], source_value['column'], source)
                if target is None:
                    raise AssertionError(('GBNL translation missing during readback', filename, source_value['row'], source_value['column'], source))
                expected = target
            if output_value['text'] != expected:
                raise AssertionError(('GBNL packaged value mismatch', filename, source_value['row'], source_value['column'], expected, output_value['text']))
            proof['gbnl_fields_checked'] += 1
    return proof

def audit_kana_residue(work, nameplates):
    residue = []
    for source, details in nameplates.items():
        target = details['target']
        if re.search('[\\u3040-\\u30ff]', target):
            residue.append({'surface': 'nameplate', 'selector': details['selector'], 'member': details['member'], 'source': source, 'target': target})
    source_root = work / 'sys' / 'DATABASE'
    for filename in ('strGame.gstr', 'strKeyHelp.gstr', 'strNameEntry.gstr', 'strOption.gstr', 'strSystem.gstr'):
        rows = gstl_native.read((source_root / filename).read_bytes())['rows']
        for row in rows:
            source = row['value']
            if not jp_text(source):
                continue
            if filename == 'strNameEntry.gstr' and row['key'] in KEYBOARD_KEYS:
                continue
            target = L.translate_gstr(filename, row)
            if target and re.search('[\\u3040-\\u30ff]', target):
                residue.append({'surface': 'GSTR', 'selector': row['key'], 'member': filename, 'source': source, 'target': target})
    translation_tables = ('dbDictionary.gbin', 'dbDisciplineItem01.gbin', 'dbDisciplineItem02.gbin', 'dbDisciplineData01.gbin', 'dbDisciplineData02.gbin', 'dbRewardOpen.gbin', 'dbOptionVoice.gbin')
    for filename in translation_tables:
        values = bws_gbnl.read((source_root / filename).read_bytes())['values']
        for value in values:
            source = value['text']
            if not jp_text(source) or (filename == 'dbDictionary.gbin' and value['column'] == 16):
                continue
            target = L.translate_gbin(filename, value['row'], value['column'], source)
            if target and re.search('[\\u3040-\\u30ff]', target):
                residue.append({'surface': 'GBNL', 'selector': f"row={value['row']};column={value['column']}", 'member': filename, 'source': source, 'target': target})
    return residue

def _write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['record_id', 'member', 'selector', 'source', 'target', 'context', 'translation_source', 'preservation', 'status'])
        writer.writerows(rows)

def build_release():
    work = WORK
    if not work.is_dir():
        raise FileNotFoundError(work)
    build_dir = work / 'build_v0_2_5_dynamic_name_variants'
    output_zip = RELEASE_DIR / f'{PATCH_STEM}.zip'
    report_base = f'[NS-JP]忍び、恋うつつ_v{VERSION}_简体中文补丁'
    output_paths = (build_dir, PATCHED_SCRIPTS_DIR, output_zip, ROOT / '解析报告' / f'{report_base}验收.md', ROOT / '解析报告' / f'{report_base}静态验收.json', ROOT / '解析报告' / f'{report_base}译文来源.csv')
    existing_paths = [path for path in output_paths if path.exists()]
    if existing_paths:
        raise FileExistsError(tuple(existing_paths))
    build_dir.mkdir()
    PATCHED_SCRIPTS_DIR.mkdir()
    archive_path = discover_translation_archive()
    database = extract_translation_database(archive_path, work)
    exact, normalized, database_rows, artifact_corrections = load_translation_index(database)
    source_root = work / 'sys' / 'WINDOW' / 'FONT'
    original_advfont = bws_ffu_font.read_uf((source_root / 'advfont.ffu').read_bytes())
    story_changes, story_stats, layout_metrics, story_ledger, nameplates, translations = translate_story_scripts(work, exact, normalized, original_advfont)
    default_name_member, default_name_blob, default_name_proof = patch_default_name(work)
    native_ips, native_save_proof, native_ledger_row = build_native_save_label_patch(work)
    native_ledger_row = ['', 'ExeFS/main', ';'.join((hex(offset) for offset in native_save_proof['raw_nso_offsets'])), native_save_proof['source'], native_save_proof['source'], 'native save-slot label', 'ExeFS IPS omitted because offsets used compressed NSO file coordinates', 'original Japanese retained', 'not packaged']
    ui_patches, ui_ledger, ui_texts, ui_stats = load_system_translation_rows(work)
    database_patches, database_ledger, database_texts, database_stats = load_database_translation_rows(work)
    dictionary_fix_proof = validate_flagged_dictionary_patch(database_patches)
    story_texts = [entry['target'] for entry in translations.values()]
    story_texts.extend((details['target'] for details in nameplates.values()))
    font_patches, font_metadata = build_fonts(work, story_texts, ui_texts, database_texts)
    font_fix_proof = validate_flagged_font_replacements(work, font_patches)
    replacements = {archive_name: {f'SCRIPT/{member}': payload for member, payload in story_changes[archive_name].items()} for archive_name in ('STORY_01', 'STORY_02')}
    replacements['STORY_01'][default_name_member] = default_name_blob
    system_changes = dict(ui_patches)
    overlap = set(system_changes) & set(database_patches)
    if overlap:
        raise AssertionError(('duplicate SYSTEM replacement members', sorted(overlap)))
    system_changes.update(database_patches)
    overlap = set(system_changes) & set(font_patches)
    if overlap:
        raise AssertionError(('duplicate SYSTEM replacement members', sorted(overlap)))
    system_changes.update(font_patches)
    replacements['SYSTEM'] = system_changes
    ips_path = build_dir / f'{BUILD_ID.upper()}.ips'
    ips_path.write_bytes(native_ips)
    rebuilt_paths = {}
    archive_proofs = {}
    for archive_name, member_replacements in replacements.items():
        if not member_replacements:
            raise AssertionError(('empty replacement CPK', archive_name))
        source_cpk = work / 'romfs' / 'CONTENTS' / f'{archive_name}.cpk'
        rebuilt_cpk = build_dir / f'{archive_name}.cpk'
        archive_proofs[archive_name] = repack_mode2(source_cpk, rebuilt_cpk, member_replacements)
        rebuilt_paths[archive_name] = rebuilt_cpk
    for archive_name, path in rebuilt_paths.items():
        source_cpk = work / 'romfs' / 'CONTENTS' / f'{archive_name}.cpk'
        source_entries = cpk_entry_map(source_cpk)
        output_entries = cpk_entry_map(path)
        if list(source_entries) != list(output_entries):
            raise AssertionError(('CPK member list changed after rebuild', archive_name))
        for member, expected_blob in replacements[archive_name].items():
            if member not in output_entries or read_cpk_member(path, member) != expected_blob:
                raise AssertionError(('rebuilt CPK member readback mismatch', archive_name, member))
    system_source = work / 'romfs' / 'CONTENTS' / 'SYSTEM.cpk'
    system_gstr_files = ('strGame.gstr', 'strKeyHelp.gstr', 'strNameEntry.gstr', 'strOption.gstr', 'strSystem.gstr')
    system_gbin_files = ('dbDictionary.gbin', 'dbDisciplineItem01.gbin', 'dbDisciplineItem02.gbin', 'dbDisciplineData01.gbin', 'dbDisciplineData02.gbin', 'dbRewardOpen.gbin', 'dbOptionVoice.gbin')
    system_readback = validate_packaged_system(system_source, rebuilt_paths['SYSTEM'], system_gstr_files, system_gbin_files)
    kana_residue = audit_kana_residue(work, nameplates)
    font_required = _ptp_config.value('text_mapping_28f39cf458')
    original_font = bws_ffu_font.read_uf((source_root / 'advfont.ffu').read_bytes())
    for font_name, required in font_required.items():
        font_blob = read_cpk_member(rebuilt_paths['SYSTEM'], f'WINDOW/FONT/{font_name}')
        parsed_font = read_uf_with_variable_glyph_payloads(font_blob) if font_name == 'font_Normal.ffu' else bws_ffu_font.read_uf(font_blob)
        missing = [char for char in required if not char.isspace() and bws_ffu_font.utf8key(char) not in parsed_font.mapping]
        if missing:
            raise AssertionError(('packaged font glyph lookup failed', font_name, missing[:30]))
        if bws_ffu_font.write_uf(parsed_font) != font_blob:
            raise AssertionError(('packaged FFU fails round trip', font_name))
        if font_name == 'advfont.ffu':
            for char in required:
                key = bws_ffu_font.utf8key(char)
                source_index = original_font.mapping.get(key)
                source_advance = original_font.glyphs[source_index][0] if source_index is not None else DEFAULT_FULLWIDTH_ADVANCE
                output_advance = parsed_font.glyphs[parsed_font.mapping[key]][0]
                if output_advance != source_advance + LETTER_SPACING:
                    raise AssertionError(('packaged dialogue glyph spacing mismatch', char, source_advance + LETTER_SPACING, output_advance))
    if output_zip.exists():
        raise FileExistsError(output_zip)
    staged_zip = build_dir / f'{PATCH_STEM}.zip'
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    payload_names = {name: f'{PREFIX}{name}.cpk' for name in ('STORY_01', 'STORY_02', 'SYSTEM')}
    payload_hashes = {payload_names[name]: sha256_file(path) for name, path in rebuilt_paths.items()}
    sums = ''.join((f'{digest}  {member}\n' for member, digest in sorted(payload_hashes.items())))
    readme = f"[NS-JP] 忍び、恋うつつ for Nintendo Switch 简体中文补丁 v{VERSION}\n\n适用对象：日版 Nintendo Switch 版，Title ID {TITLE_ID}{_ptp_config.value('text_data_8c9f2a1aec')}{MAX_LINE_ADVANCE} advance 单位（{MAX_LINE_CHARS}{_ptp_config.value('text_data_3301d44685')}{L.GLOSSARY_MAX_LINE_CHARS} 个字符。动态姓名按默认姓名宽度估算。实际控件宽度、自定义姓名长度及游戏内显示尚未运行验证。\n"
    notice = _ptp_config.value('text_data_bc41980d9a')
    patch_manifest = {'title': '忍び、恋うつつ for Nintendo Switch', 'title_id': TITLE_ID, 'build_id': BUILD_ID, 'version': VERSION, 'platform': 'Nintendo Switch', 'format': 'Atmosphere LayeredFS', 'runtime_tested': False, 'layout': {'advfont_extra_advance_units': LETTER_SPACING, 'max_line_advance_units': MAX_LINE_ADVANCE, 'fullwidth_glyphs_per_line': MAX_LINE_CHARS, 'wrap_method': 'static native same-frame text-command insertion', 'runtime_tested': False}, 'dictionary_links': {'groups_translated': story_stats['dictionary_link_groups_translated'], 'duplicate_groups_translated': story_stats['dictionary_link_duplicate_groups_translated'], 'linked_terms_validated': story_stats['dictionary_link_terms_validated'], 'unlock_commands_preserved': story_stats['dictionary_unlock_commands_preserved'], 'unlock_opcodes': [f'0x{opcode:05X}' for opcode in sorted(DICTIONARY_UNLOCK_OPS)]}, 'dynamic_name_fuzzy_matches': story_stats['translation_sqlite.rengong.fuzzy'], 'dictionary_layout': {'description_line_char_limit': L.GLOSSARY_MAX_LINE_CHARS, 'description_fields': database_stats['dictionary_description_fields'], 'description_fields_wrapped': database_stats['dictionary_description_fields_wrapped'], 'max_description_line_chars': database_stats['dictionary_description_max_line_chars'], 'line_break_token': '#n'}, 'payload_sha256': payload_hashes, 'replacements': {name: sorted(members) for name, members in replacements.items()}, 'exefs_ips': {'included': False, 'source': native_save_proof['source'], 'translation': native_save_proof['translation'], 'reason': 'Omitted after launch failure; the earlier IPS used compressed NSO file offsets instead of mapped-module offsets.'}}
    with zipfile.ZipFile(staged_zip, 'x', compression=zipfile.ZIP_STORED) as package:
        for archive_name, member_name in payload_names.items():
            package.write(rebuilt_paths[archive_name], member_name)
        package.writestr('README_简体中文.txt', readme.encode('utf-8'))
        package.writestr('译文来源与许可.txt', notice.encode('utf-8'))
        package.writestr('PATCH_MANIFEST.json', json.dumps(patch_manifest, ensure_ascii=False, indent=2).encode('utf-8'))
        package.writestr('SHA256SUMS.txt', sums.encode('ascii'))
    with zipfile.ZipFile(staged_zip) as package:
        infos = package.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(set(names)) or package.testzip() is not None:
            raise AssertionError(('ZIP duplicate member or CRC failure', names))
        invalid_exefs_prefix = f'atmosphere/contents/{TITLE_ID}/exefs/'
        if any((name.startswith(invalid_exefs_prefix) or name.lower().endswith('.ips') for name in names)):
            raise AssertionError(('unexpected ExeFS IPS in no-ExeFS hotfix', names))
        if 'SHA256SUMS.txt' not in names or 'PATCH_MANIFEST.json' not in names:
            raise AssertionError(('missing release metadata', names))
        zip_payload_names = {name for name in names if name.startswith('atmosphere/')}
        if zip_payload_names != set(payload_hashes):
            raise AssertionError(('unexpected LayeredFS payload set', sorted(zip_payload_names)))
        readback_dir = build_dir / 'zip_readback'
        readback_dir.mkdir()
        readback_paths = {}
        for archive_name, member_name in payload_names.items():
            payload = package.read(member_name)
            if sha256_bytes(payload) != payload_hashes[member_name]:
                raise AssertionError(('ZIP CPK payload hash mismatch', member_name))
            path = readback_dir / f'{archive_name}.cpk'
            path.write_bytes(payload)
            readback_paths[archive_name] = path
    zip_validation = {'valid': True, 'archive': str(staged_zip), 'members': len(names), 'payload_members': sorted(zip_payload_names), 'payload_sha256_checked': True, 'crc_checked': True, 'runtime_tested': False}
    zip_system_readback = validate_packaged_system(system_source, readback_paths['SYSTEM'], system_gstr_files, system_gbin_files)
    if zip_system_readback != system_readback:
        raise AssertionError(('system readback counts changed after ZIP', system_readback, zip_system_readback))
    for archive_name, path in readback_paths.items():
        for member, expected_blob in replacements[archive_name].items():
            if read_cpk_member(path, member) != expected_blob:
                raise AssertionError(('ZIP CPK member readback mismatch', archive_name, member))
    if output_zip.exists():
        raise FileExistsError(output_zip)
    staged_zip.replace(output_zip)
    zip_validation['archive'] = str(output_zip)
    correction_ledger = [[item['record_id'], 'translation database/rengong', item['record_id'], item['source'], item['target'], 'machine-translation artifact cleanup', 'source translation with unsupported isolated U+0489 removed', 'all other text retained', 'corrected'] for item in artifact_corrections]
    nameplate_ledger = [['', details['member'], details['selector'], source, details['template'], 'static/dynamic speaker label', 'title-specific nameplate terminology map', 'dynamic #Name macros retained where present', 'translated' if details['target'] != source else 'retained equivalent'] for source, details in sorted(nameplates.items())]
    provenance_rows = story_ledger + nameplate_ledger + ui_ledger + database_ledger + [native_ledger_row] + correction_ledger
    report_dir = ROOT / '解析报告'
    report_dir.mkdir(exist_ok=True)
    report_path = report_dir / f'{report_base}验收.md'
    proof_path = report_dir / f'{report_base}静态验收.json'
    provenance_path = report_dir / f'{report_base}译文来源.csv'
    if report_path.exists() or proof_path.exists() or provenance_path.exists():
        raise FileExistsError((report_path, proof_path, provenance_path))
    _write_csv(provenance_path, provenance_rows)
    source_cpk_hashes = {name: sha256_file(work / 'romfs' / 'CONTENTS' / f'{name}.cpk') for name in ('STORY_01', 'STORY_02', 'SYSTEM')}
    source_main_hash = sha256_file(work / 'exefs' / 'main')
    source_xci = work / 'source.xci'
    source_xci_hash = sha256_file(source_xci) if source_xci.is_file() else None
    zip_hash = sha256_file(output_zip)
    zip_size = output_zip.stat().st_size
    report_data = _ptp_config.value('text_mapping_9f1a17840c')
    proof_path.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding='utf-8')
    report_text = f"# [NS-JP] 忍び、恋うつつ 简体中文补丁 v{VERSION} 验收\n\n## 成品\n- ZIP：`{output_zip}`（{zip_size:,} 字节）\n- SHA-256：`{zip_hash}`\n- 平台/格式：Nintendo Switch / Atmosphère LayeredFS（不含 ExeFS IPS）；Title ID `{TITLE_ID}`；主程序 Build ID `{BUILD_ID}`。\n- 来源：日版提取内容；XCI SHA-256：`{source_xci_hash or '未找到'}`；主程序 SHA-256：`{source_main_hash}{_ptp_config.value('text_data_a07afc75df')}{story_stats['extractor_rows']:,} 条提取行；SQLite `rengong` 精确命中 {story_stats['extractor_exact']:,} 条，空白规范化唯一命中 {story_stats['extractor_normalized']:,} 条，含主角姓名宏句子的高置信唯一模糊命中 {story_stats['translation_sqlite.rengong.fuzzy']:,} 条，当前模型补译 {story_stats['extractor_manual']:,} 条；未匹配 {story_stats['extractor_untranslated']:,} 条。\n- 场景脚本：{story_stats['story_01_numeric_scripts'] + story_stats['story_02_numeric_scripts']} 个数值 DAT；{story_stats['modified_story_scripts']} 个脚本有写入。动态姓名宏 {story_stats['dynamic_name_macros_verified']:,} 个保留，其中 {story_stats['dynamic_name_macros_proportional_insertions']:,} 个在原译文省略姓名时按源文本相对位置恢复。\n- 补齐 STCM2L `0x2EC3C` / `0x2EC5C` 姓名备选正文 {story_stats['special_name_variant_groups']:,} 条：库内精确命中 {story_stats['special_name_variant_sqlite.rengong.exact']:,} 条、空白规范化命中 {story_stats['special_name_variant_sqlite.rengong.whitespace-normalized']:,} 条、高置信模糊命中 {story_stats['special_name_variant_sqlite.rengong.fuzzy']:,} 条；低置信或无唯一库内候选的 {story_stats['special_name_variant_model-manual']:,} 条逐条补译。默认名版与动态名版均回写并校验，姓名宏保持可变。\n- 默认名：`{default_name_member}{_ptp_config.value('text_data_bff695eb8f')}{ui_stats['translated_gstr_rows']} 条 GSTR 显示值与 {database_stats['translated_gbin_fields']}{_ptp_config.value('text_data_786f7d7f87')}{MAX_LINE_ADVANCE} advance 单位（{MAX_LINE_CHARS}{_ptp_config.value('text_data_2f7fe52146')}{layout_metrics['max_soft_line_slots']} 行/框，新增 {layout_metrics['native_soft_rows_added']:,} 行、清空 {layout_metrics['native_soft_rows_removed']:,}{_ptp_config.value('text_data_e51e92f6ef')}{L.GLOSSARY_MAX_LINE_CHARS} 个可见字符；静态回读最大行宽 {database_stats['dictionary_description_max_line_chars']} 字，处理 {database_stats['dictionary_description_fields_wrapped']} 条需要补换行的释义。\n- 修正提取器去重导致的辞典关联剧情漏写：额外回写 {story_stats['dictionary_link_duplicate_groups_translated']:,} 个已提取句子的 `#Color[23]` 词条链接副本；逐个核验并统一 {story_stats['dictionary_link_terms_validated']:,} 个链接词与辞典词头译名，缺少目标匹配时拒绝按比例错位着色；{story_stats['dictionary_unlock_commands_preserved']:,}{_ptp_config.value('text_data_4b8a4cff55')}{provenance_path}`。\n- 修正了 {len(artifact_corrections)}{_ptp_config.value('text_data_310c8b6e1e')}{system_readback['gstr_rows_checked']} 个 GSTR 行与 {system_readback['gbnl_fields_checked']}{_ptp_config.value('text_data_fb64fdc13e')}{MAX_LINE_CHARS}{_ptp_config.value('text_data_a49424977d')}{layout_metrics['max_soft_line_slots']} 行的纵向容量及游戏内画面未验证，因此不能据此保证无溢出。\n- 日文输入键盘字样、辞典读音以及图片内文字保留日文；已审计名牌假名残余 {len([item for item in kana_residue if item['surface'] == 'nameplate'])} 条，已审计 GSTR/GBNL 假名残余 {len([item for item in kana_residue if item['surface'] != 'nameplate'])}{_ptp_config.value('text_data_030a1295af')}"
    report_path.write_text(report_text, encoding='utf-8')
    return {'zip': str(output_zip), 'bytes': zip_size, 'sha256': zip_hash, 'report': str(report_path), 'proof': str(proof_path), 'provenance': str(provenance_path), 'stats': report_data}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', action='store_true', help='Build a new versioned LayeredFS release.')
    parser.parse_args()
    result = build_release()
    summary = {key: result[key] for key in ('zip', 'bytes', 'sha256', 'report', 'proof', 'provenance')}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
