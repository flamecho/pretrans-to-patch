from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
import build_revision as build
from bws_ffu_font import read_uf, utf8key
from bws_gbnl import read as read_gbnl
from bws_glossary import read as read_glossary
from bwolves_extract import scan
from cpk import CPK
from gstl_native import read as read_gstl
KANA = build.KANA
TARGET_SCRIPT_EXCLUSIONS = build.REWRITE_EXCLUDED_SCRIPT_BASENAMES

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def nonblank(font, char: str) -> bool:
    if char.isspace():
        return True
    key = utf8key(char)
    if key not in font.mapping:
        return False
    width, height, packed = font.glyphs[font.mapping[key]]
    stride = (width + 7) // 8 * 8
    if font.prefix:
        alpha = [font.prefix[8 + 4 * i + 3] for i in range(16)]
    else:
        alpha = [i * 17 for i in range(16)]
    row_bytes = stride // 2
    for row in range(height):
        for byte in packed[row * row_bytes:(row + 1) * row_bytes]:
            if alpha[byte >> 4] or alpha[byte & 15]:
                return True
    return False

def scan_script(blob: bytes, temp_root: Path, name: str) -> list:
    path = temp_root / (re.sub('[^A-Za-z0-9_.-]', '_', name) + '.bin')
    path.write_bytes(blob)
    return scan(path)

def script_members(entries: dict[str, dict]) -> list[str]:
    return sorted((name for name in entries if name.upper().startswith(('SCRIPT/', 'SCRIPT_FD/')) and name.upper().endswith('.DAT') and (Path(name).name.upper() not in TARGET_SCRIPT_EXCLUSIONS) and (Path(name).name.upper() != '1100.DAT' or name == build.VISIBLE_FD_UNLOCK_SCRIPT)))

def assert_controls_preserved(before: str, after: str, member: str, ident) -> int:
    expected = build.normalized(before) if not KANA.search(before) else before
    assert after.replace('#n', '') == expected.replace('#n', ''), (member, ident, before, after)
    bracket_macros = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
    assert bracket_macros.findall(before) == bracket_macros.findall(after), (member, ident, bracket_macros.findall(before), bracket_macros.findall(after))
    old_breaks = before.count('#n')
    new_breaks = after.count('#n')
    assert new_breaks >= old_breaks, (member, ident, old_breaks, new_breaks)
    return new_breaks - old_breaks

def verify() -> dict:
    output = build.OUTPUT
    baseline_zip = build.PATCH_DIR / build.PATCH_NAME
    report = json.loads((build.WORK / 'revision_report.json').read_text('utf-8'))
    assert report['archive'] == str(output)
    assert report['patch_version'] == '1.0.2'
    assert report['runtime_tested'] is False
    with zipfile.ZipFile(baseline_zip) as baseline_archive:
        assert sha(baseline_zip.read_bytes()) == build.PATCH_SHA256
        base_data_bytes = baseline_archive.read(build.PREFIX + 'DATA.cpk')
        base_system_bytes = baseline_archive.read(build.PREFIX + 'SYSTEM.cpk')
    with tempfile.TemporaryDirectory(prefix='bws_release_verify_', dir=build.WORK) as temp_name:
        temp = Path(temp_name)
        base_data = temp / 'base_DATA.cpk'
        base_system = temp / 'base_SYSTEM.cpk'
        package_data = temp / 'release_DATA.cpk'
        package_system = temp / 'release_SYSTEM.cpk'
        base_data.write_bytes(base_data_bytes)
        base_system.write_bytes(base_system_bytes)
        with zipfile.ZipFile(output) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names)), 'duplicate ZIP paths'
            assert archive.testzip() is None, 'ZIP CRC failure'
            assert build.PREFIX + 'DATA.cpk' in names
            assert build.PREFIX + 'SYSTEM.cpk' in names
            for required in ('安装说明.txt', '修订报告.json', 'SHA256SUMS.txt', '字体来源与授权说明.md', '字体许可/文鼎PL简报宋_ARPHICPL.txt', '字体许可/寒蝉锦书宋_LICENSE.txt', '字体许可/思源宋体_LICENSE.txt'):
                assert required in names, required
            payloads = {'DATA.cpk': archive.read(build.PREFIX + 'DATA.cpk'), 'SYSTEM.cpk': archive.read(build.PREFIX + 'SYSTEM.cpk')}
            package_data.write_bytes(payloads['DATA.cpk'])
            package_system.write_bytes(payloads['SYSTEM.cpk'])
            manifest = {}
            for line in archive.read('SHA256SUMS.txt').decode('ascii').splitlines():
                digest, path = line.split('  ', 1)
                assert path.startswith(build.PREFIX)
                assert path not in manifest
                manifest[path] = digest
            assert manifest == {build.PREFIX + 'DATA.cpk': sha(payloads['DATA.cpk']), build.PREFIX + 'SYSTEM.cpk': sha(payloads['SYSTEM.cpk'])}
            bundled_report = json.loads(archive.read('修订报告.json').decode('utf-8'))
            assert bundled_report['patch_version'] == '1.0.2'
            assert bundled_report['runtime_tested'] is False
        assert sha(payloads['DATA.cpk']) == report['cpk']['DATA.cpk']['output_sha256']
        assert sha(payloads['SYSTEM.cpk']) == report['cpk']['SYSTEM.cpk']['output_sha256']
        source_data = CPK(str(base_data))
        result_data = CPK(str(package_data))
        source_system = CPK(str(base_system))
        result_system = CPK(str(package_system))
        try:
            assert len(source_data.entries) == len(result_data.entries) == 273
            assert len(source_system.entries) == len(result_system.entries) == 11
            assert not any((result_data.hdr[key] for key in ('TocCrc', 'EnableTocCrc', 'EnableFileCrc')))
            assert not any((result_system.hdr[key] for key in ('TocCrc', 'EnableTocCrc', 'EnableFileCrc')))
            base_data_entries = build.read_entry_map(source_data)
            result_data_entries = build.read_entry_map(result_data)
            base_system_entries = build.read_entry_map(source_system)
            result_system_entries = build.read_entry_map(result_system)
            assert set(base_data_entries) == set(result_data_entries)
            assert set(base_system_entries) == set(result_system_entries)
            changed_data = set()
            unchanged_data = 0
            for member in base_data_entries:
                before_entry = base_data_entries[member]
                after_entry = result_data_entries[member]
                before_raw = source_data.raw(before_entry)
                after_raw = result_data.raw(after_entry)
                if before_raw != after_raw:
                    changed_data.add(member)
                else:
                    unchanged_data += 1
                    before_packed = source_data._read(before_entry['offset'], before_entry['FileSize'])
                    after_packed = result_data._read(after_entry['offset'], after_entry['FileSize'])
                    assert before_packed == after_packed, member
            changed_system = set()
            unchanged_system = 0
            for member in base_system_entries:
                before_entry = base_system_entries[member]
                after_entry = result_system_entries[member]
                before_raw = source_system.raw(before_entry)
                after_raw = result_system.raw(after_entry)
                if before_raw != after_raw:
                    changed_system.add(member)
                else:
                    unchanged_system += 1
                    before_packed = source_system._read(before_entry['offset'], before_entry['FileSize'])
                    after_packed = result_system._read(after_entry['offset'], after_entry['FileSize'])
                    assert before_packed == after_packed, member
            assert len(changed_data) == report['cpk']['DATA.cpk']['updated']
            assert len(changed_system) == report['cpk']['SYSTEM.cpk']['updated']
            assert changed_system == {'window/font/msgfont.ffu', 'window/font/sysfont.ffu'}
            assert unchanged_data + len(changed_data) == 273
            assert unchanged_system + len(changed_system) == 11
            msg_font = read_uf(result_system.raw(result_system_entries['window/font/msgfont.ffu']))
            dialogue_added_breaks = 0
            dialogue_rows = 0
            dialogue_max = 0.0
            glossary_added_breaks = 0
            glossary_rows = 0
            glossary_max = 0.0
            text_pairs = 0
            with tempfile.TemporaryDirectory(prefix='bws_script_verify_', dir=build.WORK) as temp_scripts:
                script_root = Path(temp_scripts)
                for member in script_members(base_data_entries):
                    before_raw = source_data.raw(base_data_entries[member])
                    after_raw = result_data.raw(result_data_entries[member])
                    if member in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'}:
                        before_rows = read_glossary(before_raw)
                        after_rows = read_glossary(after_raw)
                        assert len(before_rows) == len(after_rows)
                        for before, after in zip(before_rows, after_rows):
                            for field in ('term', 'definition'):
                                old, new = (before[field], after[field])
                                added = assert_controls_preserved(old, new, member, (before['id'], field))
                                if field == 'definition' and (not KANA.search(old)):
                                    glossary_rows += 1
                                    glossary_added_breaks += added
                                    for line in new.split('#n'):
                                        width = build.line_width(line, msg_font, dictionary=True)
                                        glossary_max = max(glossary_max, width)
                                        assert width <= 776.0 + 1e-06, (member, before['id'], line, width)
                        for before, after in zip(before_rows, after_rows):
                            assert before['reading'] == after['reading']
                            assert (before['index'], before['id'], before['group'], before['key']) == (after['index'], after['id'], after['group'], after['key'])
                        continue
                    if not before_raw.startswith(b'STCM2L') or not after_raw.startswith(b'STCM2L'):
                        assert before_raw == after_raw
                        continue
                    before_rows = scan_script(before_raw, script_root, 'before_' + member)
                    after_rows = scan_script(after_raw, script_root, 'after_' + member)
                    assert len(before_rows) == len(after_rows), member
                    for old_row, new_row in zip(before_rows, after_rows):
                        off1, role1, ident1, old_text, boundary1 = old_row
                        off2, role2, ident2, new_text, boundary2 = new_row
                        assert (role1, ident1, boundary1) == (role2, ident2, boundary2), (member, ident1, ident2)
                        added = assert_controls_preserved(old_text, new_text, member, ident1)
                        dialogue_added_breaks += added
                        text_pairs += 1
                        if role1 == 'TEXT' and (not KANA.search(old_text)):
                            dialogue_rows += 1
                            for line in new_text.split('#n'):
                                width = build.line_width(line, msg_font)
                                dialogue_max = max(dialogue_max, width)
                                assert width <= 1560.0 + 1e-06, (member, ident1, line, width)
            assert dialogue_added_breaks == report['layout_validation']['dialogue']['dialogue_soft_wraps']
            assert dialogue_rows == report['layout_validation']['dialogue']['dialogue_rows_measured']
            assert dialogue_max <= 1560.0
            assert glossary_rows == report['layout_validation']['dictionary']['glossary_definitions_measured']
            assert glossary_added_breaks == report['layout_validation']['dictionary']['glossary_soft_wraps']
            assert glossary_max <= 776.0
            visible_texts: list[tuple[str, str]] = []
            with tempfile.TemporaryDirectory(prefix='bws_visible_verify_', dir=build.WORK) as visible_temp_name:
                visible_root = Path(visible_temp_name)
                for member in script_members(result_data_entries):
                    raw = result_data.raw(result_data_entries[member])
                    if member in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'}:
                        for row in read_glossary(raw):
                            for field in ('term', 'definition'):
                                if not KANA.search(row[field]):
                                    visible_texts.append((member, row[field]))
                    elif raw.startswith(b'STCM2L'):
                        for _off, role, _ident, text, _boundary in scan_script(raw, visible_root, 'visible_' + member):
                            if role in {'TEXT', 'NAME', 'TITLE', 'OPTION'} and (not KANA.search(text)):
                                visible_texts.append((member, text))
            for member in sorted(build.DISPLAY_TABLES):
                before_rows = read_gstl(source_data.raw(base_data_entries[member]))['rows']
                after_rows = read_gstl(result_data.raw(result_data_entries[member]))['rows']
                assert len(before_rows) == len(after_rows)
                for before, after in zip(before_rows, after_rows):
                    assert (before['index'], before['id'], before['key']) == (after['index'], after['id'], after['key'])
                    expected = before['value']
                    if 'IDS_NAME_NG_WORD' not in before['key'] and (not KANA.search(expected)):
                        expected = build.normalized(expected)
                    assert after['value'] == expected
                    if 'IDS_NAME_NG_WORD' not in after['key'] and (not KANA.search(after['value'])):
                        visible_texts.append((member, after['value']))
            switch_member = 'DATABASE/dbSwitchTxt.gbin'
            before_values = read_gbnl(source_data.raw(base_data_entries[switch_member]))['values']
            after_values = read_gbnl(result_data.raw(result_data_entries[switch_member]))['values']
            assert len(before_values) == len(after_values)
            for before, after in zip(before_values, after_values):
                assert (before['row'], before['column']) == (after['row'], after['column'])
                expected = build.normalized(before['text']) if not KANA.search(before['text']) else before['text']
                assert after['text'] == expected
                if not KANA.search(after['text']):
                    visible_texts.append((switch_member, after['text']))
            visible_texts.append(('dynamic_default_name', '菲奥娜'))
            required = build.collect_required_characters(visible_texts)
            assert len(required) == report['fonts']['complete_localized_character_count']
            assert len(required) == 3140
            for old in build.NORMALIZED_OLD_CHARS:
                assert all((old not in text for _surface, text in visible_texts if not KANA.search(text))), old
            system_fonts = {label: read_uf(result_system.raw(result_system_entries[f'window/font/{label}.ffu'])) for label in ('msgfont', 'sysfont')}
            base_fonts = {label: read_uf(source_system.raw(base_system_entries[f'window/font/{label}.ffu'])) for label in ('msgfont', 'sysfont')}
            for label, font in system_fonts.items():
                expected_height = 37 if label == 'msgfont' else 45
                for char in required:
                    key = utf8key(char)
                    assert key in font.mapping, (label, char)
                    if char.isspace():
                        assert font.glyphs[font.mapping[key]] == base_fonts[label].glyphs[base_fonts[label].mapping[key]]
                    else:
                        assert nonblank(font, char), (label, char, f'U+{ord(char):04X}')
                        width, height, _pixels = font.glyphs[font.mapping[key]]
                        assert width > 0 and height == expected_height
            for label in ('msgfont', 'sysfont'):
                assert system_fonts[label].prefix == base_fonts[label].prefix
                assert system_fonts[label].footer == base_fonts[label].footer
            msg_cmap = build.font_cmap(build.MSG_FONT)
            sys_cmap = build.font_cmap(build.SYS_FONT)
            actual_lines = Counter()
            actual_char_counts = Counter()
            for _surface, text in visible_texts:
                actual_char_counts.update(build.display_chars(text))
            assert actual_char_counts.get('愛', 0) == 0
            assert actual_char_counts.get('沒', 0) == 0
            assert actual_char_counts.get('涙', 0) == 0
            assert actual_char_counts.get('涼', 0) == 0
            assert actual_char_counts.get('種', 0) == 0
            assert actual_char_counts.get('聲', 0) == 0
            assert actual_char_counts.get('裡', 0) == 0
            assert actual_char_counts.get('說', 0) == 0
            assert actual_char_counts.get('這', 0) == 0
            assert actual_char_counts.get('長', 0) == 0
            assert actual_char_counts.get('欸', 0) == 0
            assert actual_char_counts.get('／', 0) == 0
            assert actual_char_counts.get('―', 0) == 0
            assert actual_char_counts.get('・', 0) == 0
            result = {'zip': str(output), 'zip_bytes': output.stat().st_size, 'zip_sha256': sha(output.read_bytes()), 'zip_crc': 'PASS', 'manifest': 'PASS', 'title_id': build.TARGET_ID, 'data_cpk_members': len(result_data.entries), 'data_cpk_changed_members': len(changed_data), 'data_cpk_unchanged_packed_members': unchanged_data, 'system_cpk_members': len(result_system.entries), 'system_cpk_changed_members': len(changed_system), 'system_cpk_unchanged_packed_members': unchanged_system, 'visible_script_records_checked': text_pairs, 'localized_dialogue_records_width_checked': dialogue_rows, 'dialogue_max_width': dialogue_max, 'dialogue_added_soft_breaks': dialogue_added_breaks, 'dictionary_definitions_width_checked': glossary_rows, 'dictionary_max_width': glossary_max, 'dictionary_added_soft_breaks': glossary_added_breaks, 'required_localized_characters': len(required), 'message_font': {'glyphs': len(system_fonts['msgfont'].glyphs), 'ranges': build.struct_range_count(result_system.raw(result_system_entries['window/font/msgfont.ffu'])), 'cell_height_px': 37, 'font_size_px': 32, 'fallback_characters': sorted((char for char in required if not char.isspace() and ord(char) not in msg_cmap))}, 'system_font': {'glyphs': len(system_fonts['sysfont'].glyphs), 'ranges': build.struct_range_count(result_system.raw(result_system_entries['window/font/sysfont.ffu'])), 'cell_height_px': 45, 'font_size_px': 29, 'fallback_characters': sorted((char for char in required if not char.isspace() and ord(char) not in sys_cmap))}, 'translated_character_replacements': report['text_normalization']['normalized_character_occurrences'], 'runtime_tested': False}
        finally:
            source_data.f.close()
            result_data.f.close()
            source_system.f.close()
            result_system.f.close()
    (build.WORK / 'independent_readback.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=True, indent=2))

def code_is_unicode_scalar(code: int) -> bool:
    return not 55296 <= code <= 57343
if __name__ == '__main__':
    import re
    verify()
