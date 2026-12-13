"""Build a translation-only scenario archive for the original PC release."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import re
import sqlite3
import struct
import sys
import zipfile
from collections import Counter
from pathlib import Path
SCRIPTS = Path(__file__).resolve().parents[1] / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import build_kure
import clep_lzss
TAG = re.compile('<[^>"]*(?:"[^"]*"[^>"]*)*>')
TAG_NAME = re.compile('^<\\s*([A-Z]+)\\b', re.IGNORECASE)
RUBY_TEXT = re.compile('\\bTEXT="([^"]*)"')
SELECT_TEXT = re.compile('\\bTEXT="([^"]*)"')
TEXT_FILENAME = 'クレプシドラ_简体中文预翻译.txt'
MAP_FILENAME = 'clepsydra_zh_map.txt'
NAMES_FILENAME = 'clepsydra_zh_names.txt'
NAME_TRANSLATIONS = _ptp_config.value('name_translations_9a7b202b52')

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def normalized(text: str) -> str:
    return ''.join(text.split())

def load_translations(path: Path) -> dict[str, str]:
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as archive:
            candidates = [name for name in archive.namelist() if name.lower().endswith('.sqlite')]
            if len(candidates) != 1:
                raise ValueError(f'Expected one SQLite database in {path}, found {len(candidates)}')
            database_bytes = archive.read(candidates[0])
        connection = sqlite3.connect(':memory:')
        connection.deserialize(database_bytes)
    else:
        connection = sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)
    translations: dict[str, str] = {}
    try:
        rows = connection.execute('SELECT source, machineTrans FROM artificialtrans')
        for source, machine_trans in rows:
            if not source or not machine_trans:
                continue
            try:
                translation = json.loads(machine_trans).get('rengong', '')
            except (json.JSONDecodeError, TypeError):
                continue
            key = normalized(source)
            if not key or not translation:
                continue
            prior = translations.get(key)
            if prior is not None and prior != translation:
                raise ValueError(f'Conflicting Chinese translations for normalized source {source!r}')
            translations[key] = translation
    finally:
        connection.close()
    return translations

class PrivateUseMapper:

    def __init__(self) -> None:
        self.translated_to_private: dict[str, str] = {}
        self.private_to_translated: dict[str, str] = {}

    def to_native(self, text: str) -> str:
        result: list[str] = []
        for character in text:
            try:
                character.encode('cp932')
            except UnicodeEncodeError:
                if ord(character) > 65535:
                    raise ValueError(f'Cannot map non-BMP character {character!r} through CP932')
                placeholder = self.translated_to_private.get(character)
                if placeholder is None:
                    codepoint = 57344 + len(self.translated_to_private)
                    if codepoint > 59223:
                        raise ValueError('Translation requires more than 1,880 CP932 private-use glyphs')
                    placeholder = chr(codepoint)
                    self.translated_to_private[character] = placeholder
                    self.private_to_translated[placeholder] = character
                result.append(placeholder)
            else:
                result.append(character)
        return ''.join(result)

    def write(self, path: Path) -> None:
        with path.open('w', encoding='ascii', newline='\n') as output:
            for private, target in sorted(self.private_to_translated.items()):
                output.write(f'{ord(private):04X} {ord(target):04X}\n')

    def write_names(self, path: Path) -> None:
        with path.open('w', encoding='ascii', newline='\n') as output:
            for source, target in sorted(NAME_TRANSLATIONS.items(), key=lambda item: item[0].encode('cp932')):
                source_hex = source.encode('cp932').hex().upper()
                target_hex = ','.join((f'{ord(character):04X}' for character in target))
                output.write(f'{source_hex} {target_hex}\n')

def tag_name(token: str) -> str:
    match = TAG_NAME.match(token)
    return match.group(1).upper() if match else ''

def flatten_source(raw_line: str) -> tuple[str, list[int]]:
    text = build_kure.cut_comment(raw_line)
    characters: list[str] = []
    raw_positions: list[int] = []
    position = 0
    for match in TAG.finditer(text):
        literal = text[position:match.start()]
        characters.extend(literal)
        raw_positions.extend(range(position, match.start()))
        kind = tag_name(match.group(0))
        if kind in ('RUBY', 'SELECT'):
            value = (RUBY_TEXT if kind == 'RUBY' else SELECT_TEXT).search(match.group(0))
            if value:
                characters.extend(value.group(1))
                raw_positions.extend([match.start()] * len(value.group(1)))
        position = match.end()
    literal = text[position:]
    characters.extend(literal)
    raw_positions.extend(range(position, len(text)))
    return (''.join(characters), raw_positions)

def find_prefix_end(raw_line: str) -> int:
    text = build_kure.cut_comment(raw_line)
    flattened, positions = flatten_source(text)
    name = build_kure.NAME_HEAD.match(flattened)
    if name:
        return positions[name.end() - 1] + 1 if name.end() else 0
    prefix_end = 0
    for match in TAG.finditer(text):
        if match.start() != prefix_end:
            break
        kind = tag_name(match.group(0))
        if kind == 'SOUND':
            prefix_end = match.end()
            continue
        break
    first_quote = min((index for index in (flattened.find('「'), flattened.find('（')) if index >= 0), default=None)
    if first_quote is not None:
        for match in TAG.finditer(text[:positions[first_quote]]):
            if tag_name(match.group(0)) == 'KEYWORD':
                prefix_end = max(prefix_end, match.end())
    return prefix_end

def encode_translation(text: str, mapper: PrivateUseMapper) -> bytes:
    return mapper.to_native(text).encode('cp932')

def rewrite_line(raw_line: str, translation: str, mapper: PrivateUseMapper) -> bytes:
    line = build_kure.cut_comment(raw_line)
    encoded = encode_translation(translation, mapper)
    selected = TAG.search(line)
    if selected and tag_name(selected.group(0)) == 'SELECT':
        token = selected.group(0)
        source = SELECT_TEXT.search(token)
        if not source:
            raise ValueError(f'SELECT without TEXT attribute: {raw_line!r}')
        replacement = source.group(0).replace(source.group(1), encoded.decode('cp932'), 1)
        return (line[:selected.start()] + token.replace(source.group(0), replacement, 1) + line[selected.end():]).encode('cp932')
    prefix_end = find_prefix_end(line)
    source_text = build_kure.clean_line(line)
    source_length = max(1, len(source_text))
    flattened, raw_positions = flatten_source(line)
    name = build_kure.NAME_HEAD.match(flattened)
    base_visible = 0
    if prefix_end:
        for index, raw_position in enumerate(raw_positions):
            if raw_position >= prefix_end:
                base_visible = index
                break
        else:
            base_visible = len(flattened)
    retained_tags: list[tuple[int, str]] = []
    for match in TAG.finditer(line):
        kind = tag_name(match.group(0))
        if match.start() < prefix_end or kind == 'RUBY':
            continue
        visible_before = 0
        for raw_position in raw_positions:
            if raw_position >= match.start():
                break
            visible_before += 1
        relative = max(0, visible_before - base_visible)
        target_index = min(len(translation), round(relative * len(translation) / source_length))
        retained_tags.append((target_index, match.group(0)))
    prefix = line[:prefix_end]
    if name and name.group(1) in NAME_TRANSLATIONS:
        name_start = raw_positions[name.start(1)]
        name_end = raw_positions[name.end(1) - 1] + 1
        prefix = line[:name_start] + mapper.to_native(NAME_TRANSLATIONS[name.group(1)]) + line[name_end:prefix_end]
    output = bytearray(prefix.encode('cp932'))
    cursor = 0
    for target_index, token in retained_tags:
        if target_index < cursor:
            target_index = cursor
        output.extend(encode_translation(translation[cursor:target_index], mapper))
        output.extend(token.encode('cp932'))
        cursor = target_index
    output.extend(encode_translation(translation[cursor:], mapper))
    return bytes(output)

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', type=Path, required=True, help='Original ARC2 scenario container')
    parser.add_argument('--sqlite', type=Path, required=True, help='Game translation SQLite database or ZIP archive')
    parser.add_argument('--output-dir', type=Path, required=True)
    return parser.parse_args()

def build(scenario_path: Path, sqlite_path: Path, output_dir: Path) -> dict[str, object]:
    translations = load_translations(sqlite_path)
    records = clep_lzss.parse_arc2(scenario_path.read_bytes())
    extracted = clep_lzss.extract(str(scenario_path))
    if len(records) != len(extracted):
        raise ValueError('ARC2 index/extractor file count mismatch')
    mapper = PrivateUseMapper()
    rendered_lines: list[str] = []
    new_files: list[tuple[str, bytes]] = []
    counts: Counter[str] = Counter()
    missing: Counter[str] = Counter()
    order: list[tuple[str, int]] = []
    for name, data, expected_size in extracted:
        if len(data) != expected_size:
            raise ValueError(f'Unpacked size mismatch for {name}: {len(data)} != {expected_size}')
        if not build_kure.wanted(name):
            new_files.append((name, data))
            continue
        text = data.decode('cp932')
        updated: list[str] = []
        start_count = len(rendered_lines)
        for raw_line in re.split('(\\r\\n|\\n)', text):
            if raw_line in ('\r\n', '\n'):
                updated.append(raw_line)
                continue
            clean = build_kure.clean_line(raw_line)
            if not clean:
                updated.append(raw_line)
                continue
            translation = translations.get(normalized(clean))
            if translation is None:
                missing[clean] += 1
                updated.append(raw_line)
                continue
            rewritten = rewrite_line(raw_line, translation, mapper)
            updated.append(rewritten.decode('cp932'))
            rendered_lines.append(translation)
            counts['translated_dialogue_lines'] += 1
            if translation == clean:
                counts['unchanged_manual_entries'] += 1
        order.append((name, len(rendered_lines) - start_count))
        new_files.append((name, ''.join(updated).encode('cp932')))
    if missing:
        samples = '; '.join((f'{text!r} ({count})' for text, count in missing.most_common(8)))
        raise ValueError(f'SQLite is missing {sum(missing.values())} source rows: {samples}')
    if counts['translated_dialogue_lines'] != 8871:
        raise ValueError(f"Expected all 8,871 selected lines translated, got {counts['translated_dialogue_lines']}")
    output_dir.mkdir(parents=True, exist_ok=True)
    scenario_output = output_dir / 'scenario.zh'
    scenario_output.write_bytes(build_arc2(new_files))
    mapper_path = output_dir / MAP_FILENAME
    mapper.write(mapper_path)
    names_path = output_dir / NAMES_FILENAME
    mapper.write_names(names_path)
    decoded_output = clep_lzss.extract(str(scenario_output))
    if len(decoded_output) != len(new_files):
        raise ValueError('Rebuilt ARC2 file count does not match the source')
    if [name for name, _, _ in decoded_output] != [name for name, _ in new_files]:
        raise ValueError('Rebuilt ARC2 entry order does not match the source')
    decoded_lines: list[str] = []
    for name, data, expected_size in decoded_output:
        expected = next((payload for entry_name, payload in new_files if entry_name == name))
        if len(data) != expected_size or data != expected:
            raise ValueError(f'Rebuilt ARC2 payload failed read-back for {name}')
        if not build_kure.wanted(name):
            continue
        for raw_line in re.split('\\r\\n|\\n', data.decode('cp932')):
            clean = build_kure.clean_line(raw_line)
            if clean:
                decoded_lines.append(''.join((mapper.private_to_translated.get(char, char) for char in clean)))
    normalized_lines: list[str] = []
    for actual in decoded_lines:
        for translated_name in sorted(set(NAME_TRANSLATIONS.values()), key=len, reverse=True):
            if actual.startswith(translated_name):
                remainder = actual[len(translated_name):].lstrip()
                if remainder.startswith(('「', '（')):
                    actual = remainder
                    break
        normalized_lines.append(actual)
    if normalized_lines != rendered_lines:
        for index, (actual, expected) in enumerate(zip(normalized_lines, rendered_lines)):
            if actual != expected:
                raise ValueError(f'Visible translation round-trip mismatch at line {index + 1}: {actual!r} != {expected!r}')
        raise ValueError(f'Visible translation round-trip line count mismatch: {len(normalized_lines)} != {len(rendered_lines)}')
    text_path = output_dir / TEXT_FILENAME
    text_path.write_text('\n'.join(rendered_lines) + '\n', encoding='utf-8-sig', newline='\n')
    report = {'title': '[PC-JP]クレプシドラ～光と影の十字架～（硬盘版）', 'source_scenario_sha256': sha256(scenario_path), 'source_scenario_size': scenario_path.stat().st_size, 'translated_scenario_sha256': sha256(scenario_output), 'translated_scenario_size': scenario_output.stat().st_size, 'translation_database': sqlite_path.name, 'translation_database_sha256': sha256(sqlite_path), 'dialogue_files': len(order), 'dialogue_lines': counts['translated_dialogue_lines'], 'manual_entries': len(translations), 'changed_manual_entries': sum((source != target for source, target in translations.items())), 'mapped_chinese_characters': len(mapper.private_to_translated), 'mapped_glyph_capacity': 1880, 'map_sha256': sha256(mapper_path), 'names_sha256': sha256(names_path), 'speaker_name_entries': len(NAME_TRANSLATIONS), 'pretranslated_text': str(text_path.name), 'pretranslated_text_sha256': sha256(text_path), 'file_lines': {name: line_count for name, line_count in order}, 'runtime_tested': False}
    (output_dir / 'build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report

def build_arc2(files: list[tuple[str, bytes]]) -> bytes:
    if not files:
        raise ValueError('Refusing to build an empty ARC2 archive')
    encoded_names = [(name, name.encode('cp932')) for name, _ in files]
    if any((len(name) > 255 for _, name in encoded_names)):
        raise ValueError('ARC2 filename exceeds one-byte name length')
    compressed_files = [(name, lzss_compress_literals(data)) for name, data in files]
    data_offset = 16 + sum((1 + len(name) + 8 for _, name in encoded_names[1:])) + 1 + len(encoded_names[0][1])
    offsets: list[int] = []
    cursor = data_offset
    for _, data in compressed_files:
        offsets.append(cursor)
        cursor += len(data)
    output = bytearray(struct.pack('<4sIII', b'ARC2', len(files), offsets[0], len(files[0][1])))
    for index in range(1, len(files)):
        name = encoded_names[index][1]
        data = files[index][1]
        output.append(len(name))
        output.extend((byte ^ 255 for byte in name))
        output.extend(struct.pack('<II', offsets[index], len(data)))
    name0 = encoded_names[0][1]
    output.append(len(name0))
    output.extend((byte ^ 255 for byte in name0))
    if len(output) != data_offset:
        raise ValueError(f'ARC2 index length mismatch: {len(output)} != {data_offset}')
    for _, data in compressed_files:
        output.extend((byte ^ 255 for byte in data))
    return bytes(output)

def lzss_compress_literals(data: bytes) -> bytes:
    output = bytearray()
    for offset in range(0, len(data), 8):
        output.append(0)
        output.extend(data[offset:offset + 8])
    return bytes(output)
if __name__ == '__main__':
    arguments = parse_args()
    result = build(arguments.scenario, arguments.sqlite, arguments.output_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
