raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
import os
import re
import shutil
import sqlite3
import struct
import sys
import unicodedata
import zipfile
from pathlib import Path
from digit_names_zh import translate_name
from digit_scd import compress_lzs_literals, decompress_lzs, iter_commands, parse_container, parse_entries, parse_message, rebuild_scd
from digit_ui_zh import UI_TRANSLATIONS
from digit_font_zh import FONT_BUILD, build_font_patch, parse_table, utf8_key
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, _ptp_config.value('input_d4fda3e473'))
ROMFS = os.path.join(WORK, 'romfs')
SCD_DIR = os.path.join(WORK, 'scd')
EXEFS_DIR = os.path.join(WORK, 'exefs')
BUILD_DIR = os.path.join(WORK, 'build')
ARCHIVE_PATH = _ptp_config.value('input_7b354db01e')
PATCH_DIR = _ptp_config.value('input_bd29a32683')
PATCH_VERSION = 'v0.1.8'
PATCH_PATH = os.path.join(PATCH_DIR, f'[NS-JP]数乱digit for Nintendo Switch_简体中文测试补丁_{PATCH_VERSION}.zip')
TITLE_ID = '01009a60205de000'
NORMALIZED_MACROS = re.compile('(零崎)?(小)?(?:紘可|纮可|绀可)')
DEBUG_FONT_MAP_PATH = os.path.join(ROMFS, 'resource', 'DebugFont_param.bin')
DIALOGUE_BASE_ADVANCE_BUDGET = 1190
DIALOGUE_WIDTH_REDUCTION_FULLWIDTH_CHARACTERS = 3
DIALOGUE_ADVANCE_BUDGET = DIALOGUE_BASE_ADVANCE_BUDGET - DIALOGUE_WIDTH_REDUCTION_FULLWIDTH_CHARACTERS * 44
PORTRAIT_ADVANCE_BUDGET = DIALOGUE_ADVANCE_BUDGET
DIALOGUE_SCREEN_WIDTH_PX = 974
DIALOGUE_SCREEN_ADVANCE = 36
DIALOGUE_FONT_MAPS = ('KERNING.BIN', 'KERNING_ENTRY.BIN')
LINE_START_PROHIBITED = frozenset('，。！？、；：）》」』】〕〉％…,.!?;:)]}>”’」』】〉》»的了着过于和与及或')
LINE_END_PROHIBITED = frozenset('（《「『【〔〈([{<“‘')
NO_LINE_BREAK_PAIRS = frozenset(('适用', '用于'))
MANUAL_OVERRIDES = _ptp_config.value('manual_overrides_04586e3621')

def normalize(value):
    value = unicodedata.normalize('NFKC', value)
    return ''.join((character for character in value if not character.isspace()))

def load_translations():
    with zipfile.ZipFile(ARCHIVE_PATH) as archive:
        sqlite_name = next((name for name in archive.namelist() if name.endswith('.sqlite')))
        database = sqlite3.connect(':memory:')
        database.deserialize(archive.read(sqlite_name))
    values = {}
    for source, translation in database.execute("select source, json_extract(machineTrans, '$.rengong') from artificialtrans where json_extract(machineTrans, '$.rengong') is not null"):
        key = normalize(source)
        values.setdefault(key, set()).add(translation)
    conflicts = {key: sorted(value) for key, value in values.items() if len(value) != 1}
    if conflicts:
        raise ValueError(f'SQLite translation normalization conflicts: {len(conflicts)}')
    return ({key: next(iter(value)) for key, value in values.items()}, database)

def audit_debug_font_map(display_characters, native_source_characters):
    data = open(DEBUG_FONT_MAP_PATH, 'rb').read()
    if (len(data) - 64) % 2:
        raise ValueError('DebugFont_param.bin has an odd mapping size')
    mapping = struct.unpack_from(f'<{(len(data) - 64) // 2}H', data, 64)

    def unmapped(characters):
        return sorted((character for character in characters if ord(character) >= len(mapping) or mapping[ord(character)] == 65535))
    unmapped_display = unmapped(display_characters)
    unmapped_native = unmapped(native_source_characters)
    return {'debugfont_param_entries': len(mapping), 'debugfont_param_unmapped_display_count': len(unmapped_display), 'debugfont_param_unmapped_display_examples': unmapped_display[:32], 'debugfont_param_unmapped_native_source_count': len(unmapped_native), 'debugfont_param_unmapped_native_source_examples': unmapped_native[:32], 'debugfont_param_is_runtime_text_font_evidence': False}

def translate_message(raw_text, translations):
    source_text = raw_text.rstrip('\x00')
    clean_source = source_text.replace('#', '').replace('&', '紘可')
    clean_source = clean_source.replace('\\\u3000', '').replace('\\', '').strip()
    key = normalize(clean_source)
    translation = MANUAL_OVERRIDES.get(clean_source, translations.get(key))
    if translation is None:
        raise KeyError(clean_source)
    macro_count = source_text.count('&')
    if macro_count:
        translation, replaced = NORMALIZED_MACROS.subn(lambda match: (match.group(1) or '') + (match.group(2) or '') + '&', translation)
        if replaced != macro_count:
            raise ValueError(f'dynamic heroine macro mismatch: source={macro_count} restored={replaced}: {clean_source} -> {translation}')
    return (translation, clean_source, macro_count)

def load_dialogue_advances():
    profiles = {}
    for map_name in DIALOGUE_FONT_MAPS:
        rows = parse_table((FONT_BUILD / 'assets' / map_name).read_bytes())
        profile = {}
        for row in rows:
            key = struct.unpack_from('<I', row, 0)[0]
            advance = struct.unpack_from('<H', row, 8)[0]
            profile[key] = advance
        profiles[map_name] = profile
    if any((not profile for profile in profiles.values())):
        raise ValueError('Dialogue font advance tables are empty')
    return profiles

def token_advance(token, profiles):
    if token == '&':
        return sum((token_advance(character, profiles) for character in '纮可'))
    if token == '%s':
        return sum((token_advance(character, profiles) for character in token))
    key = utf8_key(token)
    missing = [name for name, profile in profiles.items() if key not in profile]
    if missing:
        raise ValueError(f'Dialogue character {token!r} is missing from {missing}')
    return max((profile[key] for profile in profiles.values()))

def tokenize_for_layout(text, profiles):
    tokens = []
    position = 0
    while position < len(text):
        if text[position] == '&':
            token = '&'
        elif text.startswith('%s', position):
            token = '%s'
        else:
            token = text[position]
        tokens.append((token, token_advance(token, profiles)))
        position += len(token)
    return tokens

def wrap_paragraph(text, profiles, advance_budget):
    tokens = tokenize_for_layout(text, profiles)
    lines = []
    line = []
    line_advance = 0
    token_index = 0
    while token_index < len(tokens):
        token, advance = tokens[token_index]
        if line and line_advance + advance > advance_budget:
            split_at = len(line)
            while split_at > 1:
                last_character = line[split_at - 1][0][-1]
                next_character = line[split_at][0][0] if split_at < len(line) else token[0]
                if last_character not in LINE_END_PROHIBITED and next_character not in LINE_START_PROHIBITED and (last_character + next_character not in NO_LINE_BREAK_PAIRS):
                    break
                split_at -= 1
            if split_at <= 1:
                split_at = len(line)
            lines.append(''.join((value for value, _advance in line[:split_at])))
            line = line[split_at:]
            line_advance = sum((value for _token, value in line))
            continue
        if not line and advance > advance_budget:
            raise ValueError(f'Single dialogue token exceeds line budget: {token!r} ({advance}>{advance_budget})')
        line.append((token, advance))
        line_advance += advance
        token_index += 1
    if line:
        lines.append(''.join((value for value, _advance in line)))
    if any((not line for line in lines)) or any((line[0] in LINE_START_PROHIBITED for line in lines[1:])):
        raise ValueError(f'Dialogue wrap produced an invalid line start: {lines!r}')
    return lines

def wrap_dialogue_text(text, profiles, advance_budget):
    paragraphs = re.split('([\\\\\\r\\n]+)', text)
    wrapped = []
    line_advances = []
    for index, part in enumerate(paragraphs):
        if index % 2:
            wrapped.append(part)
            continue
        lines = wrap_paragraph(part, profiles, advance_budget)
        wrapped.append('\\'.join(lines))
        for line in lines:
            line_advances.append({name: sum((token_advance(token, {name: profiles[name]}) for token, _ in tokenize_for_layout(line, {name: profiles[name]}))) for name in profiles})
    return (''.join(wrapped), line_advances)

def page_has_character_portrait(speaker):
    return speaker not in (65534, 65535)

def dialogue_font_budgets(profiles):
    screen_advance = profiles['KERNING.BIN'][utf8_key('可')]
    if screen_advance != DIALOGUE_SCREEN_ADVANCE:
        raise ValueError(f'Unexpected regular fullwidth advance: {screen_advance}')
    return {name: DIALOGUE_SCREEN_WIDTH_PX * profile[utf8_key('可')] // screen_advance - DIALOGUE_WIDTH_REDUCTION_FULLWIDTH_CHARACTERS * profile[utf8_key('可')] for name, profile in profiles.items()}

def reflow_translated_scripts(script_dir):
    profiles = load_dialogue_advances()
    page_budget = dialogue_font_budgets(profiles)
    map_budgets = {'no_portrait': page_budget, 'portrait': page_budget}
    summary = {'base_native_advance_budget': DIALOGUE_BASE_ADVANCE_BUDGET, 'native_advance_budget': DIALOGUE_ADVANCE_BUDGET, 'portrait_native_advance_budget': PORTRAIT_ADVANCE_BUDGET, 'width_reduction_fullwidth_characters': DIALOGUE_WIDTH_REDUCTION_FULLWIDTH_CHARACTERS, 'shared_font_maps': list(DIALOGUE_FONT_MAPS), 'messages': 0, 'messages_with_character_portrait_speaker': 0, 'messages_without_character_portrait_speaker': 0, 'portrait_speaker_messages_reflowed': 0, 'messages_reflowed': 0, 'added_soft_breaks': 0, 'maximum_lines_per_message': 0, 'maximum_line_advances': {name: 0 for name in profiles}, 'maximum_line_advances_by_page_type': {page_type: {name: 0 for name in profiles} for page_type in map_budgets}, 'font_budgets_by_page_type': map_budgets, 'messages_by_line_count': {}, 'final_scd_bytes': 0, 'final_lzs_bytes': 0, 'script_files': 0, 'runtime_tested': False}
    for script_path in sorted(Path(script_dir).glob('*.lzs')):
        original = decompress_lzs(script_path.read_bytes())
        _entry_count, bytecode_offset, bytecode_size = parse_container(original)
        bytecode = original[bytecode_offset:bytecode_offset + bytecode_size]
        rewritten_commands = bytearray()
        original_commands = list(iter_commands(bytecode))
        for _start, _end, opcode, payload in original_commands:
            if opcode != 16:
                rewritten_commands.extend(struct.pack('<HH', opcode, 4 + len(payload)) + payload)
                continue
            message = parse_message(payload)
            raw_text = message['text'].decode('utf-8')
            text = raw_text.rstrip('\x00')
            trailing_nuls = len(raw_text) - len(text)
            has_portrait = page_has_character_portrait(message['speaker'])
            page_type = 'portrait' if has_portrait else 'no_portrait'
            wrapped, line_advances = wrap_dialogue_text(text, profiles, DIALOGUE_ADVANCE_BUDGET)
            if wrapped.replace('\\', '') != re.sub('[\\\\\\r\\n]+', '', text):
                raise ValueError(f'Dialogue reflow lost text: {script_path.name}: {text!r}')
            target_text = wrapped.encode('utf-8') + b'\x00' * trailing_nuls
            if len(target_text) > 65535:
                raise ValueError(f'Reflowed dialogue exceeds native text limit: {script_path.name}')
            new_payload = payload[:message['text_length_position']] + struct.pack('<H', len(target_text)) + target_text + message['padding']
            rewritten_commands.extend(struct.pack('<HH', opcode, 4 + len(new_payload)) + new_payload)
            summary['messages'] += 1
            if has_portrait:
                summary['messages_with_character_portrait_speaker'] += 1
                summary['portrait_speaker_messages_reflowed'] += wrapped != text
            else:
                summary['messages_without_character_portrait_speaker'] += 1
            summary['messages_reflowed'] += wrapped != text
            summary['added_soft_breaks'] += wrapped.count('\\') - text.count('\\')
            line_count = max(1, len(line_advances))
            summary['maximum_lines_per_message'] = max(summary['maximum_lines_per_message'], line_count)
            count_key = str(line_count)
            summary['messages_by_line_count'][count_key] = summary['messages_by_line_count'].get(count_key, 0) + 1
            for line_advances_by_font in line_advances:
                for name, advance in line_advances_by_font.items():
                    font_budget = map_budgets[page_type][name]
                    if advance > font_budget:
                        raise ValueError(f'Dialogue line exceeds {name} budget: {script_path.name}: {advance}>{font_budget} ({page_type})')
                    summary['maximum_line_advances'][name] = max(summary['maximum_line_advances'][name], advance)
                    summary['maximum_line_advances_by_page_type'][page_type][name] = max(summary['maximum_line_advances_by_page_type'][page_type][name], advance)
        rebuilt = rebuild_scd(original, bytes(rewritten_commands))
        rebuilt_commands = list(iter_commands(rebuilt[bytecode_offset:bytecode_offset + len(rewritten_commands)]))
        if len(rebuilt_commands) != len(original_commands):
            raise ValueError(f'Dialogue reflow changed command boundaries: {script_path.name}')
        if [command[2] for command in rebuilt_commands] != [command[2] for command in original_commands]:
            raise ValueError(f'Dialogue reflow changed message/click/voice opcodes: {script_path.name}')
        if any((before[3] != after[3] for before, after in zip(original_commands, rebuilt_commands, strict=True) if before[2] != 16)):
            raise ValueError(f'Dialogue reflow modified non-message commands: {script_path.name}')
        compressed = compress_lzs_literals(rebuilt)
        if decompress_lzs(compressed) != rebuilt:
            raise ValueError(f'Dialogue reflow LZS roundtrip failed: {script_path.name}')
        script_path.write_bytes(compressed)
        summary['final_scd_bytes'] += len(rebuilt)
        summary['final_lzs_bytes'] += len(compressed)
        summary['script_files'] += 1
    summary['messages_by_line_count'] = {key: summary['messages_by_line_count'][key] for key in sorted(summary['messages_by_line_count'], key=int)}
    summary['added_utf8_bytes'] = summary['added_soft_breaks']
    summary['width_evidence'] = {'screenshot_resolution': '1280x720', 'history_text_column_left_px': 266, 'history_text_column_right_inner_px': 1240, 'available_screenshot_width_px': 974, 'estimated_entry_glyph_advance_px': 36, 'entry_logical_advance': 44, 'logical_budget_formula': 'Base width floor(974 * 44 / 36) = 1190 KERNING_ENTRY units (974 KERNING units); all dialogue pages subtract three fullwidth advances, producing 1058 KERNING_ENTRY units and 866 KERNING units.', 'wrapping_rule': 'Shared source strings use the narrower KERNING_ENTRY capacity; each emitted line is also checked against KERNING.BIN.', 'all_dialogue_pages_budget': 'All narration, heroine POV, and character dialogue subtract three fullwidth advances: 1190 - 3 * 44 = 1058 KERNING_ENTRY units and 974 - 3 * 36 = 866 KERNING units.', 'speaker_slot_handling': 'SCD speaker slots are retained for auditing, but do not change the reduced width budget.'}
    return summary

def update_command(opcode, payload, translation=None, translated_name=None):
    original_payload = payload
    message = parse_message(original_payload) if opcode in (16, 17) else None
    if message is None:
        command = struct.pack('<HH', opcode, 4 + len(original_payload)) + original_payload
        return (command, False)
    old_name = message['name']
    old_name_core = old_name.rstrip(b'\x00').decode('utf-8')
    name_trailing_nul = len(old_name) - len(old_name.rstrip(b'\x00'))
    new_name = translate_name(old_name_core).encode('utf-8') + b'\x00' * name_trailing_nul if translated_name is not None else old_name
    new_text = translation.encode('utf-8') if translation is not None else message['text']
    new_payload = original_payload[:message['name_length_position']] + struct.pack('<H', len(new_name)) + new_name + struct.pack('<H', len(new_text)) + new_text + message['padding']
    changed = new_name != old_name or translation is not None
    if len(new_payload) > 65535 - 4:
        raise ValueError(f'translated SCD command exceeds u16 size: opcode={opcode:#x} size={len(new_payload)}')
    command = struct.pack('<HH', opcode, 4 + len(new_payload)) + new_payload
    return (command, changed)

def translate_script(source_path, target_path, translations, stats, missing_names):
    original_scd = open(source_path, 'rb').read()
    _entry_count, bytecode_offset, bytecode_size = parse_container(original_scd)
    bytecode = original_scd[bytecode_offset:bytecode_offset + bytecode_size]
    rewritten_commands = bytearray()
    for _offset, _end, opcode, payload in iter_commands(bytecode):
        translation = None
        translated_name = None
        if opcode == 16:
            message = parse_message(payload)
            raw_text = message['text'].decode('utf-8').rstrip('\x00')
            translation, clean_source, macro_count = translate_message(raw_text, translations)
            stats['messages'] += 1
            stats['source_macro_occurrences'] += macro_count
            stats['restored_macro_occurrences'] += translation.count('&') - clean_source.count('&')
            stats['manual_overrides'] += clean_source in MANUAL_OVERRIDES
            stats['translation_source_bytes'] += len(raw_text.encode('utf-8'))
            stats['translation_target_bytes'] += len(translation.encode('utf-8'))
            stats['native_source_characters'].update(clean_source)
            stats['display_characters'].update(translation)
            translated_name = True
            if message['name'].rstrip(b'\x00'):
                source_name = message['name'].rstrip(b'\x00').decode('utf-8')
                stats['speaker_fields'] += 1
                stats['speaker_label_occurrences'][source_name] = stats['speaker_label_occurrences'].get(source_name, 0) + 1
                target_name = translate_name(source_name)
                stats['display_characters'].update(target_name)
                if any(('HIRAGANA' in unicodedata.name(char, '') or 'KATAKANA' in unicodedata.name(char, '') for char in target_name)):
                    missing_names.add(source_name)
        command, changed = update_command(opcode, payload, translation=translation, translated_name=translated_name)
        if changed:
            stats['modified_message_commands'] += 1
        rewritten_commands.extend(command)
    rebuilt = rebuild_scd(original_scd, bytes(rewritten_commands))
    if parse_container(rebuilt)[2] != len(rewritten_commands):
        raise ValueError(f'SCD bytecode size failed readback: {os.path.basename(source_path)}')
    for _offset, _end, opcode, payload in iter_commands(rebuilt[bytecode_offset:bytecode_offset + len(rewritten_commands)]):
        if opcode == 16:
            parse_message(payload)
    compressed = compress_lzs_literals(rebuilt)
    if decompress_lzs(compressed) != rebuilt:
        raise ValueError(f'outer LZS roundtrip failed: {os.path.basename(source_path)}')
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    with open(target_path, 'wb') as target:
        target.write(compressed)
    stats['source_scd_bytes'] += len(original_scd)
    stats['output_scd_bytes'] += len(rebuilt)
    stats['output_lzs_bytes'] += len(compressed)

def scan_cstrings(data):
    offset = 0
    while offset < len(data):
        end = data.find(b'\x00', offset)
        if end < 0:
            break
        yield (offset, end, data[offset:end])
        offset = end + 1

def patch_nso(translations, output_path, ui_report):
    try:
        import lz4.block
    except ImportError as error:
        raise RuntimeError('LZ4 Python module is required to rebuild the ExeFS NSO') from error
    original_nso = open(os.path.join(EXEFS_DIR, 'main'), 'rb').read()
    original_plain = open(os.path.join(EXEFS_DIR, 'main.uncompressed'), 'rb').read()
    text_offset, text_size = (256, struct.unpack_from('<I', original_plain, 24)[0])
    rodata_offset, rodata_size = (1409280, struct.unpack_from('<I', original_plain, 40)[0])
    data_offset, data_size = (1663232, struct.unpack_from('<I', original_plain, 56)[0])
    text = original_plain[text_offset:text_offset + text_size]
    rodata = bytearray(original_plain[rodata_offset:rodata_offset + rodata_size])
    data = original_plain[data_offset:data_offset + data_size]
    patches = dict(UI_TRANSLATIONS)
    patches['紘可'] = '纮可'
    found = {source: 0 for source in patches}
    sizes = {}
    for string_offset, string_end, raw_source in scan_cstrings(rodata):
        try:
            source = raw_source.decode('utf-8')
        except UnicodeDecodeError:
            continue
        target = patches.get(source)
        if target is None:
            continue
        encoded_target = target.encode('utf-8')
        available = string_end - string_offset
        if len(encoded_target) > available:
            sizes[source] = (available, len(encoded_target), target)
            continue
        rodata[string_offset:string_end] = encoded_target + b'\x00' * (available - len(encoded_target))
        found[source] += 1
    if sizes:
        raise ValueError(f'UI replacement exceeds original string slot: {sizes}')
    absent_ui = sorted((source for source in UI_TRANSLATIONS if not found.get(source, 0)))
    if absent_ui:
        raise ValueError(f'UI strings absent from ExeFS rodata: {absent_ui}')
    if found.get('紘可', 0) != 1:
        raise ValueError(f"expected one isolated default-given-name string, found {found.get('紘可', 0)}")
    for source, target in UI_TRANSLATIONS.items():
        target_bytes = target.encode('utf-8')
        if not any((raw_value == target_bytes for _start, _end, raw_value in scan_cstrings(rodata))):
            raise ValueError(f'translated UI string failed readback: {source} -> {target}')
    ui_report.update({'ui_strings_translated': sum((found.get(source, 0) for source in UI_TRANSLATIONS)), 'default_given_name_replacements': found.get('紘可', 0), 'default_given_name': '纮可', 'ui_string_occurrences': {source: found[source] for source in UI_TRANSLATIONS}})
    sections = [('text', text), ('rodata', bytes(rodata)), ('data', data)]
    compressed = [lz4.block.compress(section, store_size=False, mode='high_compression', compression=12) for _, section in sections]
    header = bytearray(original_nso[:256])
    module_name_offset = struct.unpack_from('<I', original_nso, 28)[0]
    module_name_size = struct.unpack_from('<I', original_nso, 44)[0]
    module_name = original_nso[module_name_offset:module_name_offset + module_name_size]
    output = bytearray(header)
    output.extend(module_name)
    file_offsets = []
    for compressed_section in compressed:
        while len(output) % 4096:
            output.append(0)
        file_offsets.append(len(output))
        output.extend(compressed_section)
    for index, offset in enumerate((16, 32, 48)):
        struct.pack_into('<I', header, offset, file_offsets[index])
        struct.pack_into('<I', header, 96 + index * 4, len(compressed[index]))
    for index, (_name, section) in enumerate(sections):
        struct.pack_into('<I', header, 160 + index * 32, int.from_bytes(hashlib.sha256(section).digest()[:4], 'little'))
    header[160:192] = hashlib.sha256(text).digest()
    header[192:224] = hashlib.sha256(bytes(rodata)).digest()
    header[224:256] = hashlib.sha256(data).digest()
    output[:256] = header
    with open(output_path, 'wb') as target:
        target.write(output)
    ui_report['nso_size'] = len(output)
    ui_report['nso_build_id'] = original_nso[64:96].hex()
    ui_report['nso_compressed_section_sizes'] = [len(section) for section in compressed]

def patch_control_nacp(output_path, ui_report):
    source_path = os.path.join(WORK, 'control_romfs', 'control.nacp')
    original = open(source_path, 'rb').read()
    patched = bytearray(original)
    language_slot = 2
    slot_offset = language_slot * 768
    localized_title = '数乱digit'.encode('utf-8')
    localized_publisher = 'Idea Factory Co., Ltd.'.encode('utf-8')
    title_field = patched[slot_offset:slot_offset + 512]
    publisher_field = patched[slot_offset + 512:slot_offset + 768]
    title_capacity = len(title_field.split(b'\x00', 1)[0])
    publisher_capacity = len(publisher_field.split(b'\x00', 1)[0])
    patched[slot_offset:slot_offset + 512] = localized_title + b'\x00' * (512 - len(localized_title))
    publisher_offset = slot_offset + 512
    patched[publisher_offset:publisher_offset + 256] = localized_publisher + b'\x00' * (256 - len(localized_publisher))
    if patched[:slot_offset] != original[:slot_offset] or patched[slot_offset + 768:] != original[slot_offset + 768:]:
        raise ValueError('NACP patch modified non-Japanese language/metadata slots')
    readback_title = bytes(patched[slot_offset:slot_offset + 512]).split(b'\x00', 1)[0].decode('utf-8')
    readback_publisher = bytes(patched[publisher_offset:publisher_offset + 256]).split(b'\x00', 1)[0].decode('utf-8')
    if readback_title != '数乱digit' or readback_publisher != 'Idea Factory Co., Ltd.':
        raise ValueError('NACP localized metadata failed readback')
    with open(output_path, 'wb') as target:
        target.write(patched)
    ui_report.update({'nacp_language_slot': language_slot, 'nacp_title': readback_title, 'nacp_publisher': readback_publisher, 'nacp_original_title_bytes': title_capacity, 'nacp_original_publisher_bytes': publisher_capacity})

def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    os.makedirs(BUILD_DIR, exist_ok=True)
    translations, database = load_translations()
    source_paths = sorted((path for path in os.listdir(SCD_DIR) if os.path.isfile(os.path.join(SCD_DIR, path))))
    if len(source_paths) != 355:
        raise ValueError(f'expected 355 decompressed SCD scripts, found {len(source_paths)}')
    stats = {'messages': 0, 'modified_message_commands': 0, 'source_macro_occurrences': 0, 'restored_macro_occurrences': 0, 'manual_overrides': 0, 'speaker_fields': 0, 'speaker_label_occurrences': {}, 'translation_source_bytes': 0, 'translation_target_bytes': 0, 'native_source_characters': set(), 'source_scd_bytes': 0, 'output_scd_bytes': 0, 'output_lzs_bytes': 0, 'display_characters': set('纮可')}
    missing_names = set()
    output_root = os.path.join(BUILD_DIR, 'atmosphere', 'contents', TITLE_ID)
    output_scripts = os.path.join(output_root, 'romfs', 'Data', 'SCD')
    for source_name in source_paths:
        source_path = os.path.join(SCD_DIR, source_name)
        target_path = os.path.join(output_scripts, source_name + '.lzs')
        translate_script(source_path, target_path, translations, stats, missing_names)
    stats['script_files'] = len(source_paths)
    stats['sqlite_rows'] = database.execute('select count(*) from artificialtrans').fetchone()[0]
    stats['normalized_translation_keys'] = len(translations)
    stats['missing_speaker_name_kana'] = sorted(missing_names)
    if missing_names:
        raise ValueError(f'untranslated kana remains in speaker labels: {sorted(missing_names)}')
    stats['runtime_tested'] = False
    stats['patch_version'] = PATCH_VERSION
    stats['display_characters'].update(''.join(UI_TRANSLATIONS.values()))
    stats['display_characters'].update('数乱digitIdea Factory Co., Ltd.')
    stats.update(audit_debug_font_map(stats.pop('display_characters'), stats.pop('native_source_characters')))
    ui_report = {}
    output_exefs = os.path.join(output_root, 'exefs')
    os.makedirs(output_exefs, exist_ok=True)
    patch_nso(translations, os.path.join(output_exefs, 'main'), ui_report)
    output_control = os.path.join(output_root, 'romfs', 'control.nacp')
    os.makedirs(os.path.dirname(output_control), exist_ok=True)
    patch_control_nacp(output_control, ui_report)
    stats.update(ui_report)
    font_output = os.path.join(output_root, 'romfs', 'Data', 'CORE.lzs')
    font_report = build_font_patch(Path(output_scripts), font_output)
    reflow_report = reflow_translated_scripts(output_scripts)
    stats['dialogue_reflow'] = reflow_report
    stats['output_scd_bytes'] = reflow_report['final_scd_bytes']
    stats['output_lzs_bytes'] = reflow_report['final_lzs_bytes']
    stats['translation_target_bytes'] += reflow_report['added_utf8_bytes']
    font_report['dialogue_reflow'] = reflow_report
    font_report_path = os.path.join(BUILD_DIR, '数乱digit_字体映射报告.json')
    with open(font_report_path, 'w', encoding='utf-8') as report:
        json.dump(font_report, report, ensure_ascii=False, indent=2)
    stats['font_patch'] = {'source': 'RomFS Data/CORE.lzs', 'font_source_sha256': font_report['font_source_sha256'], 'required_character_count': font_report['required_character_count'], 'all_required_characters_mapped': not font_report['unmapped_after_patch'], 'default_name': font_report['default_name'], 'dynamic_name_marker': font_report['dynamic_name_marker'], 'dynamic_name_default_expansion': font_report['dynamic_name_default_expansion'], 'default_name_mapping': font_report['default_name_mapping'], 'cp932_user_defined_slots_used': font_report['cp932_user_defined_slots_used'], 'output_core_lzs_sha256': font_report['output_core_lzs_sha256'], 'nameplate_style': font_report['nameplate_style'], 'dialogue_reflow': reflow_report, 'fonts': {name: {'atlas': values.get('atlas'), 'required': values['required'], 'added': values['added'], 'repainted_existing_entries': values.get('repainted_existing_entries', 0), 'relocated_existing_entries': values.get('relocated_existing_entries', 0), 'rendered_font_family': values.get('rendered_font_family'), 'localized_glyph_outline_px': values.get('localized_glyph_outline_px'), 'localized_glyph_outline_rgb': values.get('localized_glyph_outline_rgb'), 'localized_glyph_shadow': values.get('localized_glyph_shadow'), 'output_entries': values.get('output_entries', values.get('entries')), 'atlas_sha256': values.get('atlas_sha256'), 'map_sha256': values.get('map_sha256')} for name, values in font_report['fonts'].items()}, 'runtime_tested': False}
    stats['limitations'] = ['runtime_tested:false', 'All translated dialogue, including narration, heroine POV, and character dialogue, uses native soft line breaks with a three-fullwidth-character narrower budget. In-game layout still requires a new screenshot check.', 'Dialogue and UI glyphs use LXGW WenKai with their native outline styles. Existing nameplate glyphs are preserved unchanged. Of the 36 added nameplate characters, 35 alias existing native Japanese glyphs (including 纮→紘) and one character without a native counterpart uses Noto Serif SC Black. The native white unoutlined mask and FontRender vertex/material tint path are preserved. In-game rendering, kerning and name-entry behavior remain untested.', 'Image-based chapter-choice text remains in its original texture resources.', 'No game process or physical hardware was started.']
    report_path = os.path.join(output_root, '汉化构建报告.json')
    with open(report_path, 'w', encoding='utf-8') as report:
        json.dump(stats, report, ensure_ascii=False, indent=2)
    readme_path = os.path.join(BUILD_DIR, '安装说明.txt')
    readme = f"[NS-JP] 数乱digit for Nintendo Switch 简体中文测试补丁 {PATCH_VERSION}{_ptp_config.value('text_data_eb713628a2')}"
    with open(readme_path, 'w', encoding='utf-8') as readme_file:
        readme_file.write(readme)
    os.makedirs(PATCH_DIR, exist_ok=True)
    with zipfile.ZipFile(PATCH_PATH, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for directory, _subdirectories, filenames in os.walk(BUILD_DIR):
            for filename in filenames:
                full_path = os.path.join(directory, filename)
                relative = os.path.relpath(full_path, BUILD_DIR).replace(os.sep, '/')
                archive.write(full_path, relative)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f'patch={PATCH_PATH}')
if __name__ == '__main__':
    main()
