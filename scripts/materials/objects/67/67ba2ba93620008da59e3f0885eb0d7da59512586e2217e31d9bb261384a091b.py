from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import collections
import json
import re
import struct
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_42f956017a'))
import uf_font
WORK = Path(_ptp_config.value('input_3165f0088d'))
FONT_ROOT = Path(_ptp_config.value('input_a8676b3ada'))
FFU_ROOT = WORK / 'build' / 'patched_system' / 'WINDOW' / 'FONT'
FONT_SPECS = {'advfont.ffu': ('Source Han Sans SC Regular', FONT_ROOT / 'Source-Han-Sans-2.005R' / 'SourceHanSansSC-Regular.otf'), 'advfont2.ffu': ('ChillRoundF Bold', FONT_ROOT / 'CandidateFonts' / 'ChillRoundF_v3.200' / 'ChillRoundFBold.otf'), 'sysfont.ffu': ('LXGW 975 Hei SC 300W', FONT_ROOT / 'CandidateFonts' / 'LXGW975HeiSC_26.06.20' / 'LXGW975HeiSC-300W.ttf')}

def read_sfnt_cmap(path: Path) -> set[int]:
    data = path.read_bytes()
    table_count = struct.unpack_from('>H', data, 4)[0]
    tables: dict[str, tuple[int, int]] = {}
    for i in range(table_count):
        tag, _checksum, offset, length = struct.unpack_from('>4sIII', data, 12 + 16 * i)
        tables[tag.decode('latin1')] = (offset, length)
    cmap_offset, _ = tables['cmap']
    _version, subtable_count = struct.unpack_from('>HH', data, cmap_offset)
    result: set[int] = set()
    subtables = []
    for i in range(subtable_count):
        platform, encoding, relative = struct.unpack_from('>HHI', data, cmap_offset + 4 + 8 * i)
        sub_offset = cmap_offset + relative
        fmt = struct.unpack_from('>H', data, sub_offset)[0]
        if fmt in (4, 12):
            subtables.append((fmt, sub_offset, platform, encoding))
    for fmt, offset, _platform, _encoding in subtables:
        if fmt == 12:
            _format, _reserved, _length, _language, group_count = struct.unpack_from('>HHIII', data, offset)
            for i in range(group_count):
                start, end, _glyph = struct.unpack_from('>III', data, offset + 16 + 12 * i)
                result.update(range(start, end + 1))
        else:
            segment_count = struct.unpack_from('>H', data, offset + 6)[0] // 2
            cursor = offset + 14
            ends = struct.unpack_from('>' + 'H' * segment_count, data, cursor)
            cursor += 2 * segment_count + 2
            starts = struct.unpack_from('>' + 'H' * segment_count, data, cursor)
            cursor += 2 * segment_count
            deltas = struct.unpack_from('>' + 'h' * segment_count, data, cursor)
            cursor += 2 * segment_count
            range_offset_position = cursor
            range_offsets = struct.unpack_from('>' + 'H' * segment_count, data, cursor)
            for i, (start, end) in enumerate(zip(starts, ends)):
                for codepoint in range(start, end + 1):
                    if codepoint == 65535:
                        continue
                    range_offset = range_offsets[i]
                    if not range_offset:
                        glyph = codepoint + deltas[i] & 65535
                    else:
                        glyph_position = range_offset_position + 2 * i + range_offset + 2 * (codepoint - start)
                        glyph = struct.unpack_from('>H', data, glyph_position)[0]
                        if glyph:
                            glyph = glyph + deltas[i] & 65535
                    if glyph:
                        result.add(codepoint)
    return result

def strip_markup(text: str) -> str:
    text = text.replace('#W25[]', '').replace('#WEnd[]', '')
    return re.sub('#[A-Za-z0-9_]+\\[[^\\]]*\\]', '', text)

def add_text(counter: collections.Counter[str], text: str) -> None:
    counter.update((ch for ch in strip_markup(text) if ch not in '\r\n\t'))

def main() -> None:
    scopes: dict[str, collections.Counter[str]] = {'translated_story_wrappers': collections.Counter(), 'active_ui_gstr': collections.Counter(), 'changed_gbin_strings': collections.Counter()}
    wrapper_rows = json.loads((WORK / 'wrapper_rows.json').read_text(encoding='utf-8'))
    for row in wrapper_rows:
        add_text(scopes['translated_story_wrappers'], row['text'])
    active_ui = json.loads((WORK / 'gstl_ui_inventory.json').read_text(encoding='utf-8'))
    for filename in ('strGame.gstr', 'strNameEntry.gstr', 'strOption.gstr', 'strSystem.gstr'):
        for row in active_ui[filename]:
            add_text(scopes['active_ui_gstr'], row['value'])
    language_summary = json.loads((WORK / 'changed_gbin_language_summary.json').read_text(encoding='utf-8'))
    for item in language_summary:
        for text in item['chinese_without_kana_values']:
            add_text(scopes['changed_gbin_strings'], text)
    japanese_report = json.loads((WORK / 'changed_gbin_japanese.json').read_text(encoding='utf-8'))
    for item in japanese_report:
        for text in item['japanese_strings']:
            add_text(scopes['changed_gbin_strings'], text)
    source_cmaps = {filename: read_sfnt_cmap(font_path) for filename, (_face, font_path) in FONT_SPECS.items()}
    output = {'scope_counts': {}, 'fonts': {}, 'special_fallbacks': {'advfont2.ffu': {'codepoint': 'U+30F4', 'character': 'ヴ', 'source_face_has_glyph': False, 'original_game_glyph_preserved': True, 'locations': ['dbDictionary.gbin original Japanese name', 'debug/font test strings', 'ng-word table']}}}
    combined = collections.Counter()
    for scope, counter in scopes.items():
        output['scope_counts'][scope] = {'occurrences': sum(counter.values()), 'unique_characters': len(counter)}
        combined.update(counter)
    output['required_characters'] = [{'character': ch, 'occurrences': count} for ch, count in sorted(combined.items(), key=lambda item: ord(item[0]))]
    for filename, (face, font_path) in FONT_SPECS.items():
        cmap = source_cmaps[filename]
        ffu = uf_font.read_font((FFU_ROOT / filename).read_bytes())
        missing_cmap = sorted(((ch, count) for ch, count in combined.items() if ord(ch) not in cmap), key=lambda item: ord(item[0]))
        missing_ffu = sorted(((ch, count) for ch, count in combined.items() if uf_font.utf8key(ch) not in ffu.mapping), key=lambda item: ord(item[0]))
        output['fonts'][filename] = {'face': face, 'font_file': str(font_path), 'source_cmap_codepoints': len(cmap), 'existing_ffu_codepoints': len(ffu.mapping), 'combined_scope_occurrences': sum(combined.values()), 'combined_scope_unique_characters': len(combined), 'missing_from_source_face': [{'codepoint': f'U+{ord(ch):04X}', 'character': ch, 'occurrences': count} for ch, count in missing_cmap], 'missing_from_current_ffu_map': [{'codepoint': f'U+{ord(ch):04X}', 'character': ch, 'occurrences': count} for ch, count in missing_ffu]}
    out_path = WORK / 'font_coverage_audit.json'
    out_path.write_text(json.dumps(output, ensure_ascii=True, indent=2), encoding='utf-8')
    print(out_path)
    for filename, item in output['fonts'].items():
        print(filename, 'missing source glyphs', len(item['missing_from_source_face']), 'missing current FFU mappings', len(item['missing_from_current_ffu_map']))
if __name__ == '__main__':
    main()
