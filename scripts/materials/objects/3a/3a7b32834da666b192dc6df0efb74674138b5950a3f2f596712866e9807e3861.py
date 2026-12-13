"""Build an original-engine LayeredFS patch; never runs the game."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
import sqlite3
import struct
import sys
import zipfile
import argparse
from PIL import Image, ImageFont
from fontTools.ttLib import TTFont
SKILL = Path(_ptp_config.value('input_2df88837ae'))
sys.path.insert(0, str(SKILL))
sys.path.insert(1, _ptp_config.value('input_f955d6f0ef'))
from _lib import gss_lsdarc as arc
from _lib.gss_scr3 import SIZES, disasm
from distortedcode_font import configure as configure_font, glyph_index, glyph_box
from distortedcode_layout import MARKER, RETIRED_FRAGMENT, fragments, make_native_patch
from distortedcode_ui import prepare_ui, update_unicode_table
from shini_font_layout import baseline_glyph, typography
ROOT = Path(_ptp_config.value('input_82881eb47f'))
RES = ROOT / 'resources'
FONT = Path(_ptp_config.value('input_6281a694e4'))
FONT_FAMILY = 'ChillRoundF'
FONT_WEIGHT = 'Regular 400'
FONT_SIZE = 48
TITLE_ID = '0100B9701BD4E000'
PACKAGE = ROOT / 'patch'
ROMFS = PACKAGE / 'atmosphere/contents' / TITLE_ID / 'romfs'
OUT = Path(_ptp_config.value('input_5bdde74089'))
VERSION = '0.2.6'
RELEASE_VERSION = '1.0.4'
RELEASE_DATE = '20261204'
NAME = f'DistortedCode ―生者の残り香―_v{RELEASE_VERSION}_简体中文修订_{RELEASE_DATE}.zip'
TRANSLATION_ARCHIVE = Path(_ptp_config.value('input_795334ed80'))
TRANSLATION_ARCHIVE_SHA256 = 'c0ce2efade86ba436b4d4df37f6fc1d552153bf63524128186267b4d1e640903'
NORMALIZE = lambda text: re.sub('\\s+', '', text)
SYSTEM = {'AUTOEXEC', 'INIT', 'PRG_ROUTE', 'PRG_BG', 'PRG_EFFECT', 'PRG_EFFECTSTOP', 'PRG_NAME', 'PRG_PLATE', 'PRG_STAND', 'PRG_TEXT', 'RELOAD', 'SELECT', 'SELECT2', 'YURASHI', 'NAZOTOKI'}

def load_translations():
    path = TRANSLATION_ARCHIVE
    assert digest(path.read_bytes()) == TRANSLATION_ARCHIVE_SHA256
    exact = defaultdict(set)
    with zipfile.ZipFile(path) as archive:
        assert 'LICENSE' in archive.namelist() and '说明.txt' in archive.namelist()
        license_text = archive.read('LICENSE').decode('utf-8')
        source_note = archive.read('说明.txt').decode('utf-8')
        assert 'Attribution-NonCommercial-NoDerivatives 4.0 International' in license_text
        assert 'DeepSeek-V4.1-Flash' in source_note and '未校对' in source_note
        database = sqlite3.connect(':memory:')
        database.deserialize(archive.read(next((n for n in archive.namelist() if n.endswith('.sqlite')))))
        for source, machine, origin in database.execute('select source,machineTrans,origin from artificialtrans'):
            translation = json.loads(machine or '{}').get('rengong')
            if isinstance(translation, str) and translation.strip():
                for key in {source, origin} - {None, ''}:
                    exact[key].add(translation)
        database.close()
    return exact

def strip_text(text):
    text = re.sub('\\\\[ndu]', '', text)
    text = re.sub('#r([^|#]*)\\|([^#]*)#', '\\1', text)
    return re.sub('@[a-zA-Z]', '', text).strip()

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def read_operands(blob, offset, size):
    values = []
    p = offset + 6
    while p < offset + size:
        kind = blob[p]
        p += 1
        if kind == 3:
            end = blob.index(0, p, offset + size)
            values.append((kind, blob[p:end]))
            p = end + 1
        else:
            length = SIZES[kind]
            values.append((kind, blob[p:p + length]))
            p += length
    assert p == offset + size
    return values

def pack_archive(entries, blobs):
    index = bytearray(b'LSDARC V.100' + struct.pack('<I', len(entries)))
    data = bytearray()
    for entry in entries:
        blob = blobs[entry['name']]
        size = len(blob) + 2047 & ~2047
        index.extend(struct.pack('<IIII', 0, len(data), len(blob), size))
        index.extend(entry['name'].encode('cp932') + b'\x00')
        data.extend(blob)
        data.extend(b'\x00' * (size - len(blob)))
    return (bytes(index), bytes(data))

def main():
    global ROOT, RES, OUT, VERSION, NAME, PACKAGE, ROMFS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--version', default=VERSION)
    parser.add_argument('--reuse-prepared', action='store_true', help='Use inputs already verified by prepare_distortedcode.py')
    parser.add_argument('--wrap-overrides', type=Path, default=Path(__file__).with_name('soft_wrap_overrides.json'))
    args = parser.parse_args()
    ROOT = args.work.resolve()
    RES = ROOT / 'resources'
    OUT = args.output.resolve()
    VERSION = args.version
    NAME = f'DistortedCode ―生者の残り香―_v{RELEASE_VERSION}_简体中文修订_{RELEASE_DATE}.zip'
    wrap_overrides = json.loads(args.wrap_overrides.read_text(encoding='utf-8'))
    PACKAGE = ROOT / 'patch'
    ROMFS = PACKAGE / 'atmosphere/contents' / TITLE_ID / 'romfs'
    if not args.reuse_prepared:
        from prepare_distortedcode import prepare
        prepare(ROOT)
    configure_font(ROOT)
    exact = load_translations()
    normalized = defaultdict(set)
    for key, translations in exact.items():
        normalized[NORMALIZE(key)].update(translations)
    entries, source_arc = arc.load(RES / 'SCRDATA.BIN', RES / 'SCRDATA.ARC')
    scripts = {}
    replacement = {}
    op_overrides = {}
    extra_after = {}
    events = []
    adaptations = []
    expansions = []
    unresolved = []
    counts = Counter()
    original_chars = set()
    native = (ROOT / 'main.flat').read_bytes()
    for raw in native[450560:544768].split(b'\x00'):
        if not 2 <= len(raw) <= 2048:
            continue
        for encoding in ('cp932', 'utf-8'):
            try:
                text = raw.decode(encoding)
            except UnicodeError:
                continue
            if re.search('[ぁ-ヿ]', text) or (encoding == 'utf-8' and re.fullmatch('[一-龯\u3000]+', text)):
                original_chars.update(text)

    def find_translation(source):
        values = exact.get(source)
        match = 'exact'
        if not values:
            values = normalized.get(NORMALIZE(source), set())
            match = 'whitespace_key'
        if len(values) == 1:
            return (next(iter(values)), match)
        return (None, 'ambiguous' if values else 'missing')
    ui_literals, ui_choices, ui_events = prepare_ui(native, find_translation)
    counts['native_ui_translations'] = len(ui_literals)
    counts['script_ui_translations'] = len(ui_choices)
    events.extend(ui_events)
    for entry in entries:
        blob = arc.unpack_entry(source_arc, entry)
        rows, error = disasm(blob)
        assert error is None
        end = rows[-1][0] + rows[-1][2]
        assert blob[end:] == b'\x00'
        assert all(('�' not in s for row in rows for t, s in row[4] if t == 3))
        scripts[entry['name']] = (blob, rows)
        for row in rows:
            for kind, text in row[4]:
                if kind == 3:
                    original_chars.update(text)
        if entry['name'] in SYSTEM:
            for offset, op, _, ident, operands in rows:
                for operand, (kind, source) in enumerate(operands):
                    key = (entry['name'], ident, operand)
                    if key in ui_choices:
                        expected, translation = ui_choices[key]
                        assert (op, kind, source) == (92, 3, expected)
                        replacement[entry['name'], offset, operand] = translation
            continue
        pending = []
        previous_end = None

        def resolve_message(group):
            if not group:
                return
            counts['message_groups'] += 1
            source = ''.join((strip_text(r[4][0][1]) for r in group))
            variable_count = source.count('%s')
            lookup_source = source.replace('%s', '澪')
            translation, match = find_translation(lookup_source)
            base = {'script': entry['name'], 'ids': [r[3] for r in group], 'source': source, 'translation': translation, 'match': match, 'kind': 'message'}
            manual = _ptp_config.value('manual_e841708007')
            adapted = manual.get((entry['name'], tuple(base['ids'])))
            if adapted is not None:
                assert variable_count == 2 and translation is not None and (translation.count('澪') == 1)
                adaptations.append({**base, 'adapted_translation': adapted, 'reason': '按原文恢复两处动态姓名，原译将第二处姓名写为代词；保留动态姓名槽。'})
                translation = adapted
                match = 'manual_name_adaptation'
                base['match'] = match
            repairs = _ptp_config.value('repairs_9fc1857ed4')
            repair = repairs.get((entry['name'], tuple(base['ids'])))
            if repair is not None:
                adapted, reason = repair
                assert translation is not None
                adaptations.append({**base, 'adapted_translation': adapted, 'reason': reason})
                translation = adapted
                match = 'manual_translation_repair'
                base['match'] = match
            if translation is None:
                unresolved.append(base)
                counts['message_' + match] += 1
                return
            if variable_count:
                if translation.count('澪') != variable_count:
                    base['reason'] = 'dynamic_name_count_mismatch'
                    unresolved.append(base)
                    counts['dynamic_name_unresolved'] += 1
                    return
                translation = translation.replace('澪', '%s')
            if re.search('[\\x00-\\x1f\\\\#@]', translation):
                base['reason'] = 'translation_contains_control_character'
                unresolved.append(base)
                counts['unsafe_translation'] += 1
                return
            flat_translation = translation
            wrap_key = entry['name'] + '|' + ','.join(map(str, base['ids']))
            wrap = wrap_overrides.get(wrap_key)
            if wrap is not None:
                assert hashlib.sha256(flat_translation.encode('utf-8')).hexdigest() == wrap['translation_sha256'], (wrap_key, 'translation_baseline_mismatch')
                wrapped_translation = wrap['wrapped']
                assert wrapped_translation.replace('\\n', '') == flat_translation, (wrap_key, 'soft_wrap_changed_visible_text')
                assert wrapped_translation.count('%s') == flat_translation.count('%s'), (wrap_key, 'soft_wrap_moved_or_changed_dynamic_name')
                assert wrapped_translation.count('\\n') == len(wrap['lines']) - 1, (wrap_key, 'soft_wrap_count_mismatch')
                translation = wrapped_translation
                counts['soft_wrapped_message_groups'] += 1
                counts['inserted_soft_wrap_markers'] += translation.count('\\n')
            source_fragments = [row[4][0][1] for row in group]
            rebuilt = fragments(source_fragments, translation)
            assert ''.join((strip_text(s.removeprefix(MARKER)) for s in rebuilt)) == flat_translation
            name_operands = []
            for row in group:
                rest = read_operands(blob, row[0], row[2])[1:]
                if row[1] == 252:
                    assert len(rest) == 12 and all((value == b'\xff' * 4 for kind, value in rest if kind == 1))
                    name_operands.extend(((kind, value) for kind, value in rest if kind == 6))
                else:
                    assert not rest
            assert len(name_operands) == variable_count <= 12
            first = group[0]
            first_key = (entry['name'], first[0])
            additional = name_operands + [(1, b'\xff' * 4)] * (12 - variable_count) if variable_count else []
            op_overrides[first_key] = (252 if variable_count else 90, additional, True)
            replacement[*first_key, 0] = rebuilt[0]
            for row in group[1:]:
                op_overrides[entry['name'], row[0]] = (RETIRED_FRAGMENT, [], False)
                counts['retired_soft_fragment_instructions'] += 1
            if len(rebuilt) > 1:
                extra_after[first_key] = [(first[3], text) for text in rebuilt[1:]]
                expansions.append({**base, 'rewritten': rebuilt})
                counts['added_soft_continuation_instructions'] += len(rebuilt) - 1
            base['translation'] = flat_translation
            base['rewritten'] = rebuilt
            if wrap is not None:
                base['soft_wrap_status'] = wrap['status']
            events.append(base)
            counts['translated_message_groups'] += 1
            counts['translated_message_instructions'] += len(group)
            counts['match_' + match] += 1
            counts['dynamic_name_groups'] += bool(variable_count)
        for row in rows:
            offset, op, size, ident, operands = row
            strings = [(i, s) for i, (t, s) in enumerate(operands) if t == 3]
            if op in (90, 252) and strings:
                assert len(strings) == 1 and strings[0][0] == 0
                if pending:
                    assert previous_end == offset
                pending.append(row)
                previous_end = offset + size
                if re.search('\\\\u(?:\\\\d)?$', strings[0][1]):
                    continue
                resolve_message(pending)
                pending = []
            elif pending:
                raise ValueError(('noncontiguous message continuation', entry['name'], ident))
            elif op in (240, 92):
                kind = 'title' if op == 240 else 'choice'
                for oi, source in strings:
                    counts[kind + '_strings'] += 1
                    body, sep, suffix = source.rpartition(',') if op == 92 else (source, '', '')
                    if op == 92:
                        assert sep, source
                    translation, match = find_translation(body)
                    event = {'script': entry['name'], 'ids': [ident], 'source': body, 'translation': translation, 'match': match, 'kind': kind}
                    if translation is None or re.search('[\\x00-\\x1f\\\\#@]', translation):
                        unresolved.append(event)
                        counts[kind + '_unresolved'] += 1
                        continue
                    replacement[entry['name'], offset, oi] = translation + (sep + suffix if op == 92 else '')
                    events.append(event)
                    counts['translated_' + kind + '_strings'] += 1
        assert not pending
    assert counts['soft_wrapped_message_groups'] == len(wrap_overrides), (counts['soft_wrapped_message_groups'], len(wrap_overrides), 'unused or missing wrap override')
    translated_chars = set(''.join((value.replace('\\n', '') for value in replacement.values())) + ''.join((text.replace('\\n', '') for rows in extra_after.values() for _, text in rows)))
    ui_chars = set(''.join((translation.decode('utf-8') for _, _, translation in ui_literals)))
    translated_chars.update(ui_chars)
    needed_chars = original_chars | translated_chars
    cmap = TTFont(FONT).getBestCmap()
    missing_font = sorted((c for c in translated_chars if ord(c) > 32 and ord(c) not in cmap))
    if missing_font:
        offenders = [event for event in events if event.get('translation') and any((char in event['translation'] for char in missing_font))]
        (ROOT / 'font_missing_translations.json').write_text(json.dumps({'missing_chars': missing_font, 'events': offenders}, ensure_ascii=False, indent=2), encoding='utf-8')
        raise AssertionError(('missing_font', missing_font, str(ROOT / 'font_missing_translations.json')))
    char_to_code = {}
    slot_to_char = {}
    valid_codes = {}
    for lead in range(129, 240):
        for trail in range(64, 253):
            code = lead << 8 | trail
            index = glyph_index(code)
            if not index:
                continue
            try:
                char = bytes((lead, trail)).decode('cp932')
            except UnicodeError:
                continue
            if len(char) != 1:
                continue
            valid_codes.setdefault(index, (code, char))
    reserved_slots = set()
    custom_chars = []
    for char in sorted(needed_chars):
        try:
            raw = char.encode('cp932')
        except UnicodeError:
            raw = b''
        if len(raw) == 1:
            index = glyph_index(raw[0])
            char_to_code[char] = raw
            if index is not None:
                slot_to_char[index] = char
                reserved_slots.add(index)
        elif len(raw) == 2 and glyph_index(int.from_bytes(raw, 'big')):
            index = glyph_index(int.from_bytes(raw, 'big'))
            char_to_code[char] = raw
            slot_to_char[index] = char
            reserved_slots.add(index)
        elif char in translated_chars:
            custom_chars.append(char)
    free_slots = [(idx, code, char) for idx, (code, char) in sorted(valid_codes.items()) if idx not in reserved_slots]
    assert len(custom_chars) <= len(free_slots), (len(custom_chars), len(free_slots))
    mapping = []
    for char, (index, code, old) in zip(custom_chars, free_slots):
        raw = code.to_bytes(2, 'big')
        char_to_code[char] = raw
        slot_to_char[index] = char
        mapping.append({'char': char, 'code': raw.hex(), 'slot': index, 'original_char': old})
    counts['custom_chinese_characters'] = len(custom_chars)
    counts['original_reserved_glyphs'] = len(reserved_slots)
    counts['available_unused_glyphs'] = len(free_slots)

    def encode(text):
        return b''.join((char_to_code.get(c, c.encode('cp932') if c.isascii() else b'') for c in text))
    new_scripts = {}
    for name, (blob, rows) in scripts.items():
        rebuilt = bytearray(blob[:16])
        changed = 0
        for offset, op, size, ident, operands in rows:
            raw_operands = read_operands(blob, offset, size)
            override = op_overrides.get((name, offset))
            if override is not None:
                op, extra_operands, keep_text = override
                raw_operands = raw_operands[:1] + extra_operands if keep_text else []
            rewritten = bytearray()
            for oi, (kind, value) in enumerate(raw_operands):
                rewritten.append(kind)
                new = replacement.get((name, offset, oi))
                if new is not None:
                    assert kind == 3
                    value = encode(new)
                    assert value and b'\x00' not in value
                    assert len(value) == sum((len(char_to_code[c]) for c in new))
                    if new.startswith(MARKER):
                        assert len(value) + 16 * new.count('%s') <= 254, (name, ident, new)
                    changed += 1
                rewritten.extend(value)
                if kind == 3:
                    rewritten.append(0)
            assert len(rewritten) + 6 <= 65535
            rebuilt.extend(struct.pack('<HHH', op, len(rewritten) + 6, ident))
            rebuilt.extend(rewritten)
            for added_id, text in extra_after.get((name, offset), []):
                value = encode(text)
                rebuilt.extend(struct.pack('<HHH', 90, len(value) + 8, added_id) + b'\x03' + value + b'\x00')
        rebuilt.extend(blob[rows[-1][0] + rows[-1][2]:])
        new_scripts[name] = bytes(rebuilt)
        counts['modified_scripts'] += bool(changed)
        counts['modified_string_operands'] += changed
    script_index, script_archive = pack_archive(entries, new_scripts)
    ROMFS.mkdir(parents=True, exist_ok=True)
    (ROMFS / 'SCRDATA.BIN').write_bytes(script_index)
    (ROMFS / 'SCRDATA.ARC').write_bytes(script_archive)
    font_source = (ROOT / 'FONTMARU.bin').read_bytes()
    palette = font_source[18:1042]
    assert palette == bytes((channel for opacity in range(256) for channel in (255, 255, 255, opacity)))
    alpha = Image.frombytes('L', (5600, 3200), font_source[1042:])
    alpha = alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    font = ImageFont.truetype(str(FONT), FONT_SIZE)
    latin_font_size = 45
    latin_font = ImageFont.truetype(str(FONT), latin_font_size)
    replaced_glyphs = 0
    for index, char in sorted(slot_to_char.items()):
        if char not in translated_chars:
            continue
        if ord(char) not in cmap:
            continue
        width = 25 if index < 256 else 50
        render_font = latin_font if width == 25 and 32 <= ord(char) <= 126 else font
        tile = baseline_glyph(render_font, char, cell=50, sample_width=width)
        alpha.paste(tile, glyph_box(index))
        replaced_glyphs += 1
    counts['rendered_chillround_glyphs'] = replaced_glyphs
    header = font_source[:18]
    font_blob = header + palette + alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    font_entries, font_archive = arc.load(RES / 'FONTDATA.BIN', RES / 'FONTDATA.ARC')
    font_blobs = {e['name']: (ROOT / (e['name'] + '.bin')).read_bytes() for e in font_entries}
    assert all((len(font_blobs[e['name']]) == e['usz'] for e in font_entries))
    font_blobs['FONTMARU'] = font_blob
    font_blobs['UNICODE_SJIS'], counts['added_unicode_mappings'] = update_unicode_table(font_blobs['UNICODE_SJIS'], ui_chars, char_to_code)
    font_index, font_archive = pack_archive(font_entries, font_blobs)
    (ROMFS / 'FONTDATA.BIN').write_bytes(font_index)
    (ROMFS / 'FONTDATA.ARC').write_bytes(font_archive)
    reverse = {value: char for char, value in char_to_code.items() if char in translated_chars}

    def decode_patch(raw):
        parts = []
        p = 0
        while p < len(raw):
            b = raw[p]
            length = 2 if 129 <= b <= 159 or 224 <= b <= 252 else 1
            value = raw[p:p + length]
            parts.append(reverse.get(value, value.decode('cp932')))
            p += length
        return ''.join(parts)
    checked_strings = 0
    for name, (original, rows) in scripts.items():
        blob = new_scripts[name]
        new_rows, error = disasm(blob)
        added = sum((len(extra_after.get((name, row[0]), [])) for row in rows))
        assert error is None and len(rows) + added == len(new_rows)
        assert blob[:16] == original[:16]
        new_iterator = iter(new_rows)
        for row in rows:
            offset, op, size, ident, _ = row
            new_row = next(new_iterator)
            new_offset, new_op, new_size, new_ident, _ = new_row
            old_operands = read_operands(original, offset, size)
            override = op_overrides.get((name, offset))
            if override is not None:
                op, rest, keep_text = override
                old_operands = old_operands[:1] + rest if keep_text else []
            assert (op, ident) == (new_op, new_ident)
            new_operands = read_operands(blob, new_offset, new_size)
            assert len(old_operands) == len(new_operands)
            for oi, ((kind, value), (new_kind, new_value)) in enumerate(zip(old_operands, new_operands)):
                assert kind == new_kind
                expected = replacement.get((name, offset, oi))
                if expected is None:
                    assert value == new_value
                else:
                    assert decode_patch(new_value) == expected, (name, ident, oi)
                    checked_strings += 1
            for added_id, text in extra_after.get((name, offset), []):
                added_row = next(new_iterator)
                assert (added_row[1], added_row[3]) == (90, added_id)
                assert decode_patch(read_operands(blob, added_row[0], added_row[2])[0][1]) == text
        assert blob[new_rows[-1][0] + new_rows[-1][2]:] == b'\x00'
    for basename, expected in (('SCRDATA', new_scripts), ('FONTDATA', font_blobs)):
        rebuilt_entries, rebuilt_archive = arc.load(ROMFS / (basename + '.BIN'), ROMFS / (basename + '.ARC'))
        assert len(rebuilt_entries) == len(expected)
        for entry in rebuilt_entries:
            assert arc.unpack_entry(rebuilt_archive, entry) == expected[entry['name']]
    counts['verified_string_roundtrips'] = checked_strings
    counts['verified_instruction_pairs'] = sum((len(rows) for _, rows in scripts.values()))
    ips_dir = PACKAGE / 'atmosphere/exefs_patches' / f"DistortedCode_zh_{VERSION.replace('.', '')}"
    ips = make_native_patch(ROOT, ips_dir, ui_literals)
    preview_text = '「没什么特别的。昨天也正常睡着了。」\n不，我觉得没有恶化。只是，果然和哥哥见面是时隔很久了。'
    preview = Image.new('RGB', (1200, 150), '#202020')
    for line, text in enumerate(preview_text.splitlines()):
        for column, char in enumerate(text[:24]):
            if char not in char_to_code:
                continue
            raw = char_to_code[char]
            index = glyph_index(int.from_bytes(raw, 'big'))
            if index is not None:
                preview.paste((255, 255, 255), (column * 50, line * 60, column * 50 + 50, line * 60 + 50), alpha.crop(glyph_box(index)))
    preview.save(ROOT / 'chillround_preview.png')
    (ROOT / 'translation_events.json').write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding='utf-8')
    (ROOT / 'patch_unresolved.json').write_text(json.dumps(unresolved, ensure_ascii=False, indent=2), encoding='utf-8')
    (PACKAGE / '姓名模板适配.json').write_text(json.dumps(adaptations, ensure_ascii=False, indent=2), encoding='utf-8')
    (PACKAGE / '原生接排记录.json').write_text(json.dumps(expansions, ensure_ascii=False, indent=2), encoding='utf-8')
    (PACKAGE / '补译系统文案.json').write_text(json.dumps(ui_events, ensure_ascii=False, indent=2), encoding='utf-8')
    wrap_audit_path = ROOT.parent / 'audit' / 'soft_wrap_audit.json'
    wrap_audit = json.loads(wrap_audit_path.read_text(encoding='utf-8'))
    assert wrap_audit['counts']['optional_semantic_splits'] == sum((item['status'] == 'optional_semantic_split' for item in wrap_overrides.values()))
    summary = {'game': 'DistortedCode ―生者の残り香―', 'title_id': TITLE_ID, 'version': VERSION, 'release_version': RELEASE_VERSION, 'release_date': RELEASE_DATE, 'created': datetime.now().astimezone().isoformat(timespec='seconds'), 'counts': dict(counts), 'runtime_tested': False, 'soft_wrap': {'override_entries': len(wrap_overrides), 'inserted_soft_wrap_markers': counts['inserted_soft_wrap_markers'], 'audit_path': str(wrap_audit_path), 'audit_sha256': digest(wrap_audit_path.read_bytes()), 'max_display_rows': wrap_audit['method']['max_display_rows'], 'evaluated_rows_over_15_characters': wrap_audit['counts']['evaluated_rows_over_15_characters'], 'pause_boundaries_used': wrap_audit['counts']['pause_boundaries_used'], 'pause_boundaries_held_for_context_review': wrap_audit['counts']['pause_boundaries_held_for_context_review']}, 'source_hashes': {p.name: digest(p.read_bytes()) for p in RES.iterdir() if p.is_file()}, 'font_sha256': digest(FONT.read_bytes()), 'font_missing_translated_chars': missing_font, 'font_family': FONT_FAMILY, 'font_weight': FONT_WEIGHT, 'font_layout': {**typography(str(FONT), font.size), 'raster_size_px': FONT_SIZE, 'cell': 50, 'half_width': 25, 'latin_raster_size_px': latin_font_size, 'palette': 'original BGRA'}, 'translation_source': {'archive': TRANSLATION_ARCHIVE.name, 'archive_sha256': TRANSLATION_ARCHIVE_SHA256, 'database_rows': 37600, 'note': 'Source archive identifies its rengong field as unproofread DeepSeek-V4.1-Flash machine translation.', 'license': 'CC BY-NC-ND 4.0'}, 'unresolved_count': len(unresolved), 'custom_encoding': mapping, 'extra_after': {name + ':' + str(offset): rows for (name, offset), rows in extra_after.items() if rows}, 'files': {p.relative_to(PACKAGE).as_posix(): {'size': p.stat().st_size, 'sha256': digest(p.read_bytes())} for p in [*ROMFS.iterdir(), ips]}}
    (PACKAGE / '构建摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (PACKAGE / '待核对条目.json').write_text(json.dumps(unresolved, ensure_ascii=False, indent=2), encoding='utf-8')
    (PACKAGE / 'SHA256SUMS.txt').write_text(''.join((f"{meta['sha256']}  {name}\n" for name, meta in summary['files'].items())), encoding='ascii')
    (PACKAGE / 'ChillRoundF_LICENSE.txt').write_bytes(FONT.with_name('LICENSE.txt').read_bytes())
    with zipfile.ZipFile(TRANSLATION_ARCHIVE) as source_archive:
        (PACKAGE / '译库LICENSE_CC_BY_NC_ND_4.0.txt').write_bytes(source_archive.read('LICENSE'))
    inherited_license = ROOT.parent / 'patch_reference' / 'LICENSE'
    if inherited_license.is_file():
        (PACKAGE / 'LICENSE').write_bytes(inherited_license.read_bytes())
    source_notice = f"译文来源：{TRANSLATION_ARCHIVE.name}{_ptp_config.value('text_data_e79844e989')}"
    (PACKAGE / '译库来源说明.txt').write_text(source_notice, encoding='utf-8')
    readme = f"# DistortedCode ―生者の残り香― 简体中文修订补丁 v{RELEASE_VERSION}\n\n适用 Title ID：`{TITLE_ID}{_ptp_config.value('text_data_4b1ec3bcae')}{counts['verified_instruction_pairs']:,} 条指令及 {checked_strings:,} 个回填字符串；本版新增 {counts['inserted_soft_wrap_markers']:,}{_ptp_config.value('text_data_540f8fe6d2')}"
    (PACKAGE / '安装说明.md').write_text(readme, encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / NAME
    assert not path.exists(), 'Refuse to overwrite an existing deliverable'
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for file in sorted(PACKAGE.rglob('*')):
            if file.is_file():
                z.write(file, str(file.relative_to(PACKAGE)).replace('\\', '/'))
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        embedded = json.loads(z.read('构建摘要.json'))
        for name, meta in embedded['files'].items():
            member = z.read(name)
            assert len(member) == meta['size'] and digest(member) == meta['sha256']
    summary['archive'] = {'path': str(path), 'size': path.stat().st_size, 'sha256': digest(path.read_bytes())}
    (ROOT / 'patch_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'counts': dict(counts), 'unresolved': len(unresolved), 'archive': summary['archive']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
