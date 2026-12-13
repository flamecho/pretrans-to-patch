import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import struct
import zipfile
import zlib
from pathlib import Path
import UnityPy
from fontTools.ttLib import TTFont
TITLE_ID = '0100DA201E0DA000'
PATCH_VERSION = '0.1.1'
JAPANESE = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
TEXT_OPS = (b'\x06\x01', b'\x06\x03')
NORMAL_BOX_WIDTH = 850.0
NORMAL_BOX_HEIGHT = 150.0
NARRATION_BOX_HEIGHT = 620.0
FONT_SIZE = 32.0
LINE_SPACING = 0.7
BREAK_AFTER = set('，。！？、；：…—～')
OPENING_PUNCTUATION = set('「『（【《〈〔{(')
CLOSING_PUNCTUATION = set('，。！？、；：…」』）】》〉〕}、!?,.;:')
LOCALIZE_OVERRIDES = _ptp_config.value('localize_overrides_22c5c93e2a')
NAME_TRANSLATIONS = _ptp_config.value('name_translations_7d422ae410')
PREFAB_TEXT = _ptp_config.value('prefab_text_5d2e345b16')

def normalize_source(text):
    return ''.join((character for character in text if character not in ' \t\u3000'))

def clean_script_text(text):
    text = text.replace('\x01\u3000', '').replace('\x01', '')
    text = ''.join((character for character in text if ord(character) >= 32 or character == '\u3000'))
    return text.strip('\u3000 \\t')

def extract_zip_sqlite(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        candidates = [entry for entry in archive.infolist() if entry.file_size > 1000000]
        if len(candidates) != 1:
            raise ValueError(f'Expected one SQLite member, found {len(candidates)}')
        entry = candidates[0]
        archive.fp.seek(entry.header_offset)
        header = archive.fp.read(30)
        signature, _, _, method, _, _, _, _, _, name_length, extra_length = struct.unpack('<IHHHHHIIIHH', header)
        if signature != 67324752:
            raise ValueError('Invalid ZIP local header')
        archive.fp.seek(entry.header_offset + 30 + name_length + extra_length)
        compressed = archive.fp.read(entry.compress_size)
    if method == 0:
        return compressed
    if method == 8:
        return zlib.decompress(compressed, -15)
    raise ValueError(f'Unsupported SQLite compression method: {method}')

def load_translations(zip_path):
    database = sqlite3.connect(':memory:')
    database.deserialize(extract_zip_sqlite(zip_path))
    translations = {}
    for source, machine_trans in database.execute('select source,machineTrans from artificialtrans'):
        translated = json.loads(machine_trans or '{}').get('rengong', '')
        if not translated:
            continue
        key = normalize_source(source)
        previous = translations.get(key)
        if previous is not None and previous != translated:
            raise ValueError(f'Conflicting human translations for {source!r}')
        translations[key] = translated
    database.close()
    return translations

def load_csv(path):
    with open(path, 'r', encoding='utf-8-sig', newline='') as source_file:
        return list(csv.DictReader(source_file))

def write_csv(path, rows, fieldnames):
    with open(path, 'w', encoding='utf-8', newline='') as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def name_id_before(data, position, name_ids):
    for candidate in range(position - 2, max(-1, position - 60), -1):
        if data[candidate] == 6 and data[candidate + 1] == 0 and (candidate + 2 < len(data)) and (data[candidate + 2] in name_ids):
            return data[candidate + 2]
    return None

def decoded_payload(data, text_start, text_end):
    raw_text = data[text_start:text_end]
    last_opcode = max(raw_text.rfind(b'\x06\x01'), raw_text.rfind(b'\x06\x03'))
    if last_opcode >= 0:
        text_start += last_opcode + 2
        raw_text = raw_text[last_opcode + 2:]
    try:
        text = raw_text.decode('utf-8')
    except UnicodeDecodeError:
        return (None, text_start)
    return (clean_script_text(text), text_start)

def collect_csr_texts(data, name_ids):
    records = []
    for opcode in TEXT_OPS:
        for match in re.finditer(re.escape(opcode), data):
            text_start = match.end()
            text_end = data.find(b'\x00', text_start)
            if text_end < 0:
                continue
            clean, payload_start = decoded_payload(data, text_start, text_end)
            if not clean or not JAPANESE.search(clean):
                continue
            current_name_id = name_id_before(data, match.start(), name_ids)
            narration = current_name_id in (0, 98)
            export_text = clean
            if not narration and opcode == b'\x06\x03':
                export_text = '（' + clean + '）'
            elif not narration and opcode == b'\x06\x01':
                export_text = '「' + clean + '」'
            records.append({'position': match.start(), 'start': payload_start, 'end': text_end, 'opcode': opcode, 'name_id': current_name_id, 'narration': narration, 'source': export_text})
    for opcode in (b'\x04\x10', b'\x04\x11'):
        for match in re.finditer(re.escape(opcode), data):
            text_start = match.end()
            if opcode == b'\x04\x11' and text_start < len(data) and (data[text_start] == 0):
                text_start += 1
            text_end = data.find(b'\x00', text_start)
            if text_end < 0:
                continue
            clean, payload_start = decoded_payload(data, text_start, text_end)
            if clean and JAPANESE.search(clean):
                records.append({'position': match.start(), 'start': payload_start, 'end': text_end, 'opcode': opcode, 'name_id': None, 'narration': False, 'source': clean})
    records.sort(key=lambda record: record['position'])
    return records

def strip_export_quotes(text, record):
    if record['narration']:
        return text
    if record['opcode'] == b'\x06\x01' and text.startswith('「') and text.endswith('」'):
        return text[1:-1]
    if record['opcode'] == b'\x06\x03' and text.startswith('（') and text.endswith('）'):
        return text[1:-1]
    return text

def create_advance_map(font_path):
    font = TTFont(str(font_path))
    character_map = font.getBestCmap()
    metrics = font['hmtx'].metrics
    advances = {codepoint: metrics[glyph_name][0] for codepoint, glyph_name in character_map.items()}
    return (advances, font['head'].unitsPerEm)

def measure(text, advances, scale):
    return sum((advances.get(ord(character), 0) for character in text)) * scale

def wrap_paragraph(text, advances, scale, max_width):
    if not text:
        return ['']
    lines = []
    start = 0
    while start < len(text):
        indent = '' if not lines else '\u3000'
        available_width = max_width - measure(indent, advances, scale)
        used_width = 0.0
        end = start
        while end < len(text):
            glyph_width = measure(text[end], advances, scale)
            if used_width + glyph_width > available_width and end > start:
                break
            if glyph_width > available_width:
                raise ValueError(f'Glyph exceeds text box width: {text[end]!r}')
            used_width += glyph_width
            end += 1
        if end == len(text):
            lines.append(indent + text[start:end])
            break
        candidate = end
        while candidate > start and candidate < len(text) and (text[candidate] in CLOSING_PUNCTUATION):
            candidate -= 1
        if candidate > start and text[candidate - 1] in OPENING_PUNCTUATION:
            candidate -= 1
        punctuation_candidates = [position for position in range(max(start + 1, candidate - 5), candidate + 1) if text[position - 1] in BREAK_AFTER]
        if punctuation_candidates:
            candidate = punctuation_candidates[-1]
        whitespace_candidates = [position for position in range(max(start + 1, candidate - 8), candidate + 1) if text[position - 1] == ' ']
        if whitespace_candidates:
            candidate = whitespace_candidates[-1]
        if candidate <= start:
            candidate = end
        segment = text[start:candidate].rstrip()
        if not segment:
            candidate = end
            segment = text[start:candidate]
        while candidate < len(text) and text[candidate] == ' ':
            candidate += 1
        if measure(indent + segment, advances, scale) > max_width:
            raise ValueError(f'Wrapped line exceeds text box width: {segment!r}')
        lines.append(indent + segment)
        start = candidate
    return lines

def reflow_text(text, advances, units_per_em, is_narration):
    scale = FONT_SIZE / units_per_em
    lines = []
    for paragraph in text.split('\n'):
        paragraph_lines = wrap_paragraph(paragraph, advances, scale, NORMAL_BOX_WIDTH)
        if lines and paragraph_lines:
            paragraph_lines[0] = '\u3000' + paragraph_lines[0]
        lines.extend(paragraph_lines)
    height = NARRATION_BOX_HEIGHT if is_narration else NORMAL_BOX_HEIGHT
    maximum_lines = int(height // (FONT_SIZE * LINE_SPACING))
    if len(lines) > maximum_lines:
        raise ValueError(f'Text needs {len(lines)} lines but its native box fits {maximum_lines}: {text[:80]!r}')
    maximum_width = max((measure(line, advances, scale) for line in lines), default=0.0)
    return ('\x01'.join(lines), len(lines), maximum_width)

def patch_csr(path, output_path, translations, name_ids, advances, units_per_em):
    original = path.read_bytes()
    if original[:8] != b'CSR1.00\x00':
        raise ValueError(f'Unexpected CSR signature in {path.name}')
    header_size = struct.unpack_from('<I', original, 8)[0]
    if header_size < 12 or (header_size - 12) % 8:
        raise ValueError(f'Invalid CSR header size in {path.name}: {header_size}')
    records = collect_csr_texts(original, name_ids)
    payload_replacements = {}
    widths = []
    wrapped_counts = []
    for record in records:
        key = normalize_source(record['source'])
        translated = translations.get(key)
        if translated is None:
            raise ValueError(f"Missing human translation in {path.name}@{record['position']}: {record['source']!r}")
        translated = strip_export_quotes(translated, record)
        wrapped, line_count, width = reflow_text(translated, advances, units_per_em, record['narration'])
        if '\x00' in wrapped:
            raise ValueError(f"Translated text contains NUL in {path.name}@{record['position']}")
        payload_key = (record['start'], record['end'])
        replacement = wrapped.encode('utf-8')
        previous_replacement = payload_replacements.get(payload_key)
        if previous_replacement is not None and previous_replacement != replacement:
            raise ValueError(f"Conflicting text payload translations in {path.name}@{record['position']}")
        payload_replacements[payload_key] = replacement
        widths.append(width)
        wrapped_counts.append(line_count)
    edits = [(start, end, replacement) for (start, end), replacement in sorted(payload_replacements.items())]
    if not edits:
        return {'records': 0, 'bytes_before': len(original), 'bytes_after': len(original), 'max_width': 0.0, 'max_lines': 0}
    new_data = bytearray(original)
    for start, end, replacement in reversed(edits):
        new_data[start:end] = replacement

    def remap_offset(offset):
        absolute_offset = offset + header_size
        delta = 0
        for start, end, replacement in edits:
            if absolute_offset <= start:
                break
            if absolute_offset >= end:
                delta += len(replacement) - (end - start)
            else:
                raise ValueError(f'CSR label offset points into translated text in {path.name}')
        return absolute_offset + delta - header_size
    entry_count = (header_size - 12) // 8
    for entry_index in range(entry_count):
        entry_offset = 12 + entry_index * 8 + 4
        old_offset = struct.unpack_from('<I', original, entry_offset)[0]
        new_offset = remap_offset(old_offset)
        if new_offset < 0 or new_offset > 4294967295:
            raise ValueError(f'CSR offset overflow in {path.name}')
        struct.pack_into('<I', new_data, entry_offset, new_offset)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(new_data)
    return {'records': len(records), 'payloads': len(edits), 'bytes_before': len(original), 'bytes_after': len(new_data), 'max_width': round(max(widths), 2), 'max_lines': max(wrapped_counts)}

def translated_localize(rows, translations):
    translated_rows = []
    japanese_fields = []
    for row in rows:
        source = row['Jp']
        translation = LOCALIZE_OVERRIDES.get(row['ID'], translations.get(normalize_source(source)))
        if translation is None:
            raise ValueError(f"Missing localize translation for ID {row['ID']}: {source!r}")
        source_placeholders = re.findall('\\{\\d+\\}', source)
        target_placeholders = re.findall('\\{\\d+\\}', translation)
        if sorted(source_placeholders) != sorted(target_placeholders):
            raise ValueError(f"Format placeholders changed for localize ID {row['ID']}")
        output_row = dict(row)
        output_row['Jp'] = translation
        translated_rows.append(output_row)
        japanese_fields.append(translation)
    return (translated_rows, japanese_fields)

def translated_album(rows, translations):
    translated_rows = []
    for row in rows:
        source = row['Jp']
        translation = translations.get(normalize_source(source))
        if translation is None:
            raise ValueError(f'Missing album-title translation for {source!r}')
        output_row = dict(row)
        output_row['Jp'] = translation
        translated_rows.append(output_row)
    return translated_rows

def translated_names(rows):
    translated_rows = []
    for row in rows:
        translation = NAME_TRANSLATIONS.get(row['ID'])
        if translation is None:
            raise ValueError(f"Missing character-name translation for ID {row['ID']}: {row['Jp']!r}")
        output_row = dict(row)
        output_row['Jp'] = translation
        translated_rows.append(output_row)
    return translated_rows

def patch_prefabs(prefab_source, prefab_output, font_path, translated_texts, reuse_root=None):
    font_data = font_path.read_bytes()
    prefab_output.mkdir(parents=True, exist_ok=True)
    bundle_reports = {}
    modified_text_count = 0
    font_count = 0
    wrap_component_count = 0
    wrap_component_names = []
    reuse_reports = {}
    reuse_prefab_directory = None
    if reuse_root is not None:
        reuse_prefab_directory = reuse_root / 'atmosphere' / 'contents' / TITLE_ID / 'romfs' / 'Data' / 'StreamingAssets' / 'prefab'
        reuse_report_path = reuse_root / 'verification.json'
        if not reuse_report_path.is_file() or not reuse_prefab_directory.is_dir():
            raise FileNotFoundError(f'Reusable patch data not found under {reuse_root}')
        reuse_report = json.loads(reuse_report_path.read_text(encoding='utf-8'))
        if reuse_report.get('title_id') != TITLE_ID:
            raise ValueError(f"Cannot reuse assets from title {reuse_report.get('title_id')!r}")
        reuse_reports = reuse_report.get('jp_bundles', {})
    for bundle_path in sorted(prefab_source.glob('*.jp')):
        if reuse_prefab_directory is not None and bundle_path.name != 'advui.jp':
            reuse_path = reuse_prefab_directory / bundle_path.name
            previous_report = reuse_reports.get(bundle_path.name)
            if previous_report is None:
                raise FileNotFoundError(f'Reusable prefab is missing: {reuse_path}')
            if reuse_path.is_file():
                shutil.copyfile(reuse_path, prefab_output / bundle_path.name)
            elif previous_report['texts'] or previous_report['fonts']:
                raise FileNotFoundError(f'Reusable prefab is missing: {reuse_path}')
            bundle_reports[bundle_path.name] = {'texts': previous_report['texts'], 'fonts': previous_report['fonts'], 'wrap_components': 0, 'reused': True}
            modified_text_count += previous_report['texts']
            font_count += previous_report['fonts']
            continue
        environment = UnityPy.load(str(bundle_path))
        game_objects = {object_reader.path_id: object_reader.read().m_Name for object_reader in environment.objects if object_reader.type.name == 'GameObject'}
        bundle_text_count = 0
        bundle_font_count = 0
        bundle_wrap_count = 0
        for object_reader in environment.objects:
            if object_reader.type.name == 'Font':
                tree = object_reader.read_typetree()
                tree['m_FontData'] = font_data
                tree['m_FontNames'] = ['LXGW WenKai']
                object_reader.save_typetree(tree)
                bundle_font_count += 1
            elif object_reader.type.name == 'MonoBehaviour':
                tree = object_reader.read_typetree()
                text = tree.get('m_Text')
                game_object = tree.get('m_GameObject', {})
                game_object_id = game_object.get('m_PathID', 0) if isinstance(game_object, dict) else 0
                game_object_name = game_objects.get(game_object_id, '')
                changed = False
                if bundle_path.name == 'advui.jp' and game_object_name in {'MainText', 'NarrationText'}:
                    font_data_settings = tree.get('m_FontData')
                    if not isinstance(font_data_settings, dict) or 'm_HorizontalOverflow' not in font_data_settings:
                        raise ValueError(f'Missing horizontal-wrap settings on advui.jp/{game_object_name}')
                    font_data_settings['m_HorizontalOverflow'] = 0
                    bundle_wrap_count += 1
                    wrap_component_names.append(game_object_name)
                    changed = True
                if not isinstance(text, str):
                    if changed:
                        object_reader.save_typetree(tree)
                    continue
                replacement = PREFAB_TEXT.get((bundle_path.name, game_object_name, text))
                if replacement is None:
                    replacement = translated_texts.get((bundle_path.name, game_object_name, text))
                if replacement is not None and replacement != text:
                    tree['m_Text'] = replacement
                    bundle_text_count += 1
                    changed = True
                if changed:
                    object_reader.save_typetree(tree)
        if bundle_font_count or bundle_text_count or bundle_wrap_count:
            environment.save(pack='original', out_path=str(prefab_output))
            modified_text_count += bundle_text_count
            font_count += bundle_font_count
            wrap_component_count += bundle_wrap_count
        bundle_reports[bundle_path.name] = {'texts': bundle_text_count, 'fonts': bundle_font_count, 'wrap_components': bundle_wrap_count}
    if sorted(wrap_component_names) != ['MainText', 'NarrationText']:
        raise ValueError(f'Expected both native ADV text wrap components, got {wrap_component_names!r}')
    return (bundle_reports, modified_text_count, font_count, wrap_component_count)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--romfs', required=True)
    parser.add_argument('--translation-zip', required=True)
    parser.add_argument('--font', required=True)
    parser.add_argument('--font-license', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--reuse-from')
    parser.add_argument('--title-id', default=TITLE_ID)
    arguments = parser.parse_args()
    romfs_root = Path(arguments.romfs)
    translation_zip = Path(arguments.translation_zip)
    font_path = Path(arguments.font)
    font_license = Path(arguments.font_license)
    output_root = Path(arguments.out)
    reuse_root = Path(arguments.reuse_from) if arguments.reuse_from else None
    if output_root.exists():
        raise FileExistsError(f'Output path already exists: {output_root}')
    streaming_assets = romfs_root / 'Data' / 'StreamingAssets'
    csr_source = streaming_assets / 'csr'
    prefab_source = streaming_assets / 'prefab'
    localize_source = streaming_assets / 'localize.csv'
    names_source = streaming_assets / 'localize_name.csv'
    album_source = streaming_assets / 'album_data.csv'
    if not csr_source.is_dir() or not prefab_source.is_dir() or (not localize_source.is_file()) or (not names_source.is_file()) or (not album_source.is_file()):
        raise FileNotFoundError('RomFS does not contain the expected OPERAHOUSE StreamingAssets')
    translations = load_translations(translation_zip)
    localize_rows = load_csv(localize_source)
    album_rows = translated_album(load_csv(album_source), translations)
    name_rows = load_csv(names_source)
    name_ids = {int(row['ID']) for row in name_rows}
    advances, units_per_em = create_advance_map(font_path)
    localize_rows, localize_texts = translated_localize(localize_rows, translations)
    names_rows = translated_names(name_rows)
    all_font_text = [row['Jp'] for row in localize_rows] + [row['Jp'] for row in album_rows] + [row['Jp'] for row in names_rows]
    all_font_text.extend(PREFAB_TEXT.values())
    missing_glyphs = sorted({character for text in all_font_text for character in text if ord(character) not in advances})
    if missing_glyphs:
        raise ValueError(f'Wenkai is missing output glyphs: {missing_glyphs[:20]!r}')
    title_root = output_root / 'atmosphere' / 'contents' / arguments.title_id / 'romfs'
    destination_assets = title_root / 'Data' / 'StreamingAssets'
    csr_output = destination_assets / 'csr'
    csr_output.mkdir(parents=True, exist_ok=True)
    csr_reports = {}
    story_records = 0
    for csr_path in sorted(csr_source.glob('adv*.CSR')):
        report = patch_csr(csr_path, csr_output / csr_path.name, translations, name_ids, advances, units_per_em)
        csr_reports[csr_path.name] = report
        story_records += report['records']
    if story_records != 9865:
        raise ValueError(f'Expected 9,865 translated CSR text records, got {story_records}')
    write_csv(destination_assets / 'localize.csv', localize_rows, list(localize_rows[0].keys()))
    write_csv(destination_assets / 'album_data.csv', album_rows, list(album_rows[0].keys()))
    write_csv(destination_assets / 'localize_name.csv', names_rows, list(names_rows[0].keys()))
    translated_text_map = _ptp_config.value('translated_text_map_c6eb5b2f27')
    all_font_text.extend(translated_text_map.values())
    missing_glyphs = sorted({character for text in all_font_text for character in text if ord(character) not in advances})
    if missing_glyphs:
        raise ValueError(f'Wenkai is missing UI/name glyphs: {missing_glyphs[:20]!r}')
    prefab_reports, prefab_text_count, font_count, wrap_component_count = patch_prefabs(prefab_source, destination_assets / 'prefab', font_path, translated_text_map, reuse_root)
    license_directory = output_root / 'LICENSES'
    license_directory.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(font_license, license_directory / 'LXGW-WenKai-OFL.txt')
    readme = chr(10).join([f'# ChineseFix v{PATCH_VERSION}', '', 'Atmosphere LayeredFS patch for title ID `' + arguments.title_id + '`.', '', 'Install by merging the `atmosphere` directory into the microSD root.', 'This patch edits CSR text, localization/name tables, and Japanese Unity text/font assets. Image and CG assets are not translated or modified.', '', 'The default protagonist name is localized separately from the dynamic player-name slot. Formatting placeholders such as `{0}` and `{1}`, CSR control codes, branches, and voice references are preserved.', '', 'Static validation only; `runtime_tested: false`. Requires the original Japanese game files.', ''])
    (output_root / 'README.md').write_text(readme, encoding='utf-8', newline='\n')
    report = {'title_id': arguments.title_id, 'version': PATCH_VERSION, 'runtime_tested': False, 'source_csr_text_records': story_records, 'localize_rows': len(localize_rows), 'album_title_rows': len(album_rows), 'translated_name_rows': len(names_rows), 'name_ids': sorted((int(row['ID']) for row in names_rows)), 'jp_bundles': prefab_reports, 'prefab_text_updates': prefab_text_count, 'native_text_wrap_components_updated': wrap_component_count, 'font_assets_updated': font_count, 'font_family': 'LXGW WenKai', 'image_assets_modified': 0, 'csr': csr_reports}
    (output_root / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(output_root), 'csr_text_records': story_records, 'localize_rows': len(localize_rows), 'album_title_rows': len(album_rows), 'name_rows': len(names_rows), 'prefab_text_updates': prefab_text_count, 'font_assets_updated': font_count, 'runtime_tested': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
