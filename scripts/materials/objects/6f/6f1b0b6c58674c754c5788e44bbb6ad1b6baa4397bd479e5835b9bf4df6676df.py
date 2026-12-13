from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
TOOLS = Path(_ptp_config.value('input_0c6ee61deb'))
VN_SCRIPTS = Path(_ptp_config.value('input_86cb272751'))
WORK = Path(_ptp_config.value('input_445fa3dc87'))
PREVIOUS_WORK = Path(_ptp_config.value('input_581bc44b2e'))
PATCH_DIR = Path(_ptp_config.value('input_44825e5aa3'))
PATCH_NAME = '[NS-JP]BLACK WOLVES SAGA -Weiβ und Schwarz-_v1.0.0_简体中文补丁_霞鹜文楷_20261122.zip'
PATCH_SHA256 = 'c29ba97f4ed1abb873e8aa1a6ea3849737f78e1fde096c47f982923e1883b912'
TARGET_ID = '010049A022BA0000'
PREFIX = f'atmosphere/contents/{TARGET_ID}/romfs/CONTENTS/'
OUTPUT = PATCH_DIR / '[NS-JP]BLACK WOLVES SAGA -Weiβ und Schwarz-_v1.0.2_简体中文字体与简体字修订_20261204.zip'
FONT_ROOT = Path(_ptp_config.value('input_16786b62de'))
MSG_FONT = FONT_ROOT / '文鼎PL简报宋' / 'gbsn00lp.ttf'
SYS_FONT = FONT_ROOT / '寒蝉锦书宋' / 'ChillJinshuSongCCBold.otf'
MSG_FALLBACK = FONT_ROOT / 'source-han-serif' / 'SourceHanSerifSC-Regular.otf'
SYS_FALLBACK = FONT_ROOT / 'source-han-serif' / 'SourceHanSerifSC-SemiBold.otf'
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(VN_SCRIPTS))
sys.path.insert(0, str(PREVIOUS_WORK / 'pydeps'))
sys.path.insert(0, str(PREVIOUS_WORK))
from PIL import ImageFont
from fontTools.ttLib import TTFont
from bws_ffu_font import UF, glyph, read_uf, utf8key, write_uf
from bws_gbnl import read as read_gbnl
from bws_gbnl import rewrite as rewrite_gbnl
from bws_glossary import read as read_glossary
from bws_glossary import rewrite as rewrite_glossary
from bws_repair_stcm import rewrite as rewrite_stcm
from bwolves_extract import EXCLUDE_FILES, scan
from cpk import CPK
from gstl_native import read as read_gstl
from gstl_native import rewrite as rewrite_gstl
from make_font_preview import half_pixel_stroke_glyph
KANA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff]')
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#[A-Za-z]+')
NAME_MACRO = '#Name[1]'
DISPLAY_TABLES = {'DATABASE/strSystem.gstr', 'DATABASE/strOption.gstr', 'DATABASE/strGame.gstr', 'DATABASE/strNameEntry.gstr'}
REWRITE_EXCLUDED_SCRIPT_BASENAMES = {'901.DAT', '910.DAT', '1000.DAT', '3000.DAT', '10000.DAT'}
VISIBLE_FD_UNLOCK_SCRIPT = 'SCRIPT_fd/1100.DAT'
CHAR_MAP = str.maketrans(_ptp_config.value('text_mapping_87624d4ba2'))
NORMALIZED_OLD_CHARS = set('―・愛欸沒涙涼種聲裡說這長／')
FALLBACK_EXPECTED = set('♪啰瘆瞭窣窸食～')
SPACE_CHAR = '\u3000'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def normalized(text: str) -> str:
    return text.translate(CHAR_MAP)

def display_chars(text: str) -> set[str]:
    text = MACRO.sub('', text)
    return {char for char in text if ord(char) >= 32 and ord(char) != 127}

def font_cmap(path: Path) -> set[int]:
    with TTFont(path, lazy=True) as font:
        cmap = font.getBestCmap()
        assert cmap is not None
        return set(cmap)

def read_entry_map(archive: CPK) -> dict[str, dict]:
    entries = {entry['name'].replace('\\', '/'): entry for entry in archive.entries}
    assert len(entries) == len(archive.entries)
    return entries

def cpk_member_replacements(archive_path: Path, stage_root: Path, replacements: dict[str, bytes], cpk_name: str) -> dict[str, Path]:
    replacement_paths: dict[str, Path] = {}
    for member, payload in replacements.items():
        safe_parts = Path(member.replace('\\', '/')).parts
        assert safe_parts and all((part not in {'', '.', '..'} for part in safe_parts))
        target = stage_root / 'members' / cpk_name / Path(*safe_parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        assert target.read_bytes() == payload
        replacement_paths[member] = target
    return replacement_paths

def maybe_record(surface: str, selector: str | int, role: str, before: str, after: str, ledger: list[dict], changed_counts: Counter, localized_strings: list[tuple[str, str]]) -> None:
    localized_strings.append((surface, after))
    if before == after:
        return
    per_char = {old: before.count(old) for old in sorted(NORMALIZED_OLD_CHARS, key=ord) if before.count(old)}
    assert per_char
    assert all((after.count(old) == 0 for old in per_char))
    assert Counter(MACRO.findall(before)) == Counter(MACRO.findall(after))
    for old, count in per_char.items():
        changed_counts[old] += count
    ledger.append({'surface': surface, 'selector': selector, 'role': role, 'before': before, 'after': after, 'changed_characters': per_char})

def collect_script_edits(data_archive: CPK, stage_root: Path, ledger: list[dict], changed_counts: Counter, localized_strings: list[tuple[str, str]]) -> tuple[dict[str, dict[int, tuple[str, str]]], Counter, dict[str, bytes]]:
    script_edits: dict[str, dict[int, tuple[str, str]]] = defaultdict(dict)
    script_stats = Counter()
    member_output: dict[str, bytes] = {}
    temp_root = stage_root / 'script_scan'
    temp_root.mkdir(parents=True, exist_ok=True)
    entries = read_entry_map(data_archive)
    for member, entry in entries.items():
        upper = member.upper()
        if not upper.startswith(('SCRIPT/', 'SCRIPT_FD/')) or not upper.endswith('.DAT'):
            continue
        if member in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'}:
            raw = data_archive.raw(entry)
            rows = read_glossary(raw)
            values = {}
            for row in rows:
                for field in ('term', 'definition'):
                    before = row[field]
                    if KANA.search(before):
                        continue
                    after = normalized(before)
                    maybe_record(member, row['id'], field, before, after, ledger, changed_counts, localized_strings)
                    if after != before:
                        values[row['index'], field] = after
            if values:
                rebuilt, count = rewrite_glossary(raw, values)
                assert count == len(values)
                member_output[member] = rebuilt
                script_stats['glossary_fields'] += count
                script_stats['glossary_records'] += len({index for index, _ in values})
            continue
        if Path(member).name.upper() in REWRITE_EXCLUDED_SCRIPT_BASENAMES:
            continue
        if Path(member).name.upper() == '1100.DAT' and member != VISIBLE_FD_UNLOCK_SCRIPT:
            continue
        raw = data_archive.raw(entry)
        if not raw.startswith(b'STCM2L'):
            continue
        scan_path = temp_root / (re.sub('[^A-Za-z0-9_.-]', '_', member) + '.bin')
        scan_path.write_bytes(raw)
        values: dict[int, tuple[str, str]] = {}
        rows = scan(scan_path)
        for off, role, ident, before, _boundary in rows:
            if KANA.search(before):
                continue
            after = normalized(before)
            maybe_record(member, ident, role, before, after, ledger, changed_counts, localized_strings)
            if after != before:
                values[off + 56] = (before, after)
        script_stats['visible_script_records'] += len([row for row in rows if not KANA.search(row[3])])
        if values:
            script_edits[member] = values
            script_stats['changed_script_members'] += 1
            script_stats['changed_script_records'] += len(values)
    return (script_edits, script_stats, member_output)

def collect_table_edits(data_archive: CPK, ledger: list[dict], changed_counts: Counter, localized_strings: list[tuple[str, str]]) -> tuple[dict[str, bytes], Counter]:
    replacements: dict[str, bytes] = {}
    stats = Counter()
    entries = read_entry_map(data_archive)
    for member in sorted(DISPLAY_TABLES):
        raw = data_archive.raw(entries[member])
        table = read_gstl(raw)
        values = {}
        for row in table['rows']:
            before = row['value']
            if 'IDS_NAME_NG_WORD' in row['key'] or KANA.search(before):
                continue
            after = normalized(before)
            maybe_record(member, row['key'], 'GSTR', before, after, ledger, changed_counts, localized_strings)
            if after != before:
                values[row['key']] = after
        if values:
            rebuilt, changed = rewrite_gstl(raw, values)
            assert len(changed) == len(values)
            replacements[member] = rebuilt
            stats['changed_gstr_members'] += 1
            stats['changed_gstr_rows'] += len(changed)
    switch_member = 'DATABASE/dbSwitchTxt.gbin'
    raw = data_archive.raw(entries[switch_member])
    table = read_gbnl(raw)
    values = {}
    for row in table['values']:
        before = row['text']
        if KANA.search(before):
            continue
        after = normalized(before)
        maybe_record(switch_member, f"{row['row']}:{row['column']}", 'GBNL', before, after, ledger, changed_counts, localized_strings)
        if after != before:
            values[row['row'], row['column']] = after
    if values:
        rebuilt = rewrite_gbnl(raw, values)
        replacements[switch_member] = rebuilt
        stats['changed_gbnl_members'] += 1
        stats['changed_gbnl_fields'] += len(values)
    return (replacements, stats)

def collect_required_characters(localized_strings: list[tuple[str, str]]) -> set[str]:
    required: set[str] = set()
    for _surface, text in localized_strings:
        required.update(display_chars(text))
    required.update(display_chars('菲奥娜'))
    return required

def raster_font(source_blob: bytes, primary_path: Path, fallback_path: Path, characters: set[str], label: str) -> tuple[bytes, dict]:
    base = read_uf(source_blob)
    assert write_uf(base) == source_blob
    cell_height = base.glyphs[0][1]
    assert cell_height == (37 if label == 'msgfont' else 45)
    assert all((glyph_row[1] == cell_height for glyph_row in base.glyphs))
    if label == 'msgfont':
        primary_cmap = font_cmap(primary_path)
        fallback_cmap = font_cmap(fallback_path)
        baseline = 30
        font_size = 32
        for char in characters:
            if char.isspace():
                assert utf8key(char) in base.mapping
            else:
                assert ord(char) in primary_cmap or ord(char) in fallback_cmap or utf8key(char) in base.mapping, (label, char, f'U+{ord(char):04X}')
        output = UF(base.header, base.prefix, base.footer, list(base.glyphs), dict(base.mapping))
        usage = Counter()
        for char in sorted(characters, key=ord):
            key = utf8key(char)
            if char.isspace():
                usage['preserved_space'] += 1
                continue
            if ord(char) in primary_cmap:
                packed_glyph = half_pixel_stroke_glyph(primary_path, char, cell_height, baseline, output.prefix, font_size)
                usage['approved_primary'] += 1
            elif ord(char) in fallback_cmap:
                packed_glyph = half_pixel_stroke_glyph(fallback_path, char, cell_height, baseline, output.prefix, font_size)
                usage['serif_fallback'] += 1
            else:
                assert key in output.mapping, (label, char)
                usage['preserved_existing_symbol'] += 1
                continue
            if key in output.mapping:
                output.glyphs[output.mapping[key]] = packed_glyph
            else:
                output.mapping[key] = len(output.glyphs)
                output.glyphs.append(packed_glyph)
    else:
        primary_cmap = font_cmap(primary_path)
        fallback_cmap = font_cmap(fallback_path)
        primary_face = ImageFont.truetype(str(primary_path), 29)
        fallback_face = ImageFont.truetype(str(fallback_path), 29)
        baseline = 36
        output = UF(base.header, base.prefix, base.footer, list(base.glyphs), dict(base.mapping))
        usage = Counter()
        for char in sorted(characters, key=ord):
            key = utf8key(char)
            if char.isspace():
                assert key in output.mapping
                usage['preserved_space'] += 1
                continue
            if ord(char) in primary_cmap:
                packed_glyph = glyph(primary_face, char, cell_height, baseline, palette=output.prefix)
                usage['approved_primary'] += 1
            elif ord(char) in fallback_cmap:
                packed_glyph = glyph(fallback_face, char, cell_height, baseline, palette=output.prefix)
                usage['serif_fallback'] += 1
            else:
                assert key in output.mapping, (label, char)
                usage['preserved_existing_symbol'] += 1
                continue
            if key in output.mapping:
                output.glyphs[output.mapping[key]] = packed_glyph
            else:
                output.mapping[key] = len(output.glyphs)
                output.glyphs.append(packed_glyph)
    packed = write_uf(output)
    check = read_uf(packed)
    assert check.mapping == output.mapping and check.glyphs == output.glyphs
    assert check.prefix == base.prefix and check.footer == base.footer
    assert write_uf(check) == packed
    for char in characters:
        assert utf8key(char) in check.mapping, (label, char, f'U+{ord(char):04X}')
        if char.isspace():
            continue
        width, height, pixels = check.glyphs[check.mapping[utf8key(char)]]
        assert width > 0 and height == cell_height and any(pixels), (label, char, f'U+{ord(char):04X}')
    return (packed, {'glyphs': len(check.glyphs), 'ranges': struct_range_count(packed), 'required_characters': len(characters), 'rendered_by': dict(usage), 'cell_height_px': cell_height, 'font_size_px': font_size if label == 'msgfont' else 29, 'baseline_px': baseline, 'fallback_font': str(fallback_path), 'primary_font': str(primary_path), 'source_header_sha256': sha(source_blob[:32]), 'prefix_sha256': sha(check.prefix), 'footer_sha256': sha(check.footer)})

def struct_range_count(blob: bytes) -> int:
    import struct
    endian = '<' if blob[:2] == b'UF' else '>'
    return struct.unpack_from(endian + 'H', blob, 2)[0]

def glyph_width(font, char: str) -> float:
    return (font.glyphs[font.mapping[utf8key(char)]][0] + 5) * 56 / 37

def dictionary_glyph_width(font, char: str) -> float:
    return (font.glyphs[font.mapping[utf8key(char)]][0] + 2) * 42 / 37

def expanded_tokens(text: str) -> list[str]:
    tokens = re.findall('#Name\\[1\\]|[\\s\\S]', text)
    expanded = []
    for token in tokens:
        if token == NAME_MACRO:
            expanded.extend('菲奥娜')
        else:
            expanded.append(token)
    return expanded

def line_width(text: str, font, dictionary: bool=False) -> float:
    width_fn = dictionary_glyph_width if dictionary else glyph_width
    total = 0.0
    tokens = re.findall('#Name\\[1\\]|#[A-Za-z]+\\[[^\\]]*\\]|#[A-Za-z]+|[\\s\\S]', text)
    expanded = []
    for token in tokens:
        if token == NAME_MACRO:
            expanded.extend('菲奥娜')
        elif token.startswith('#'):
            continue
        else:
            expanded.append(token)
    for token in expanded:
        if token == NAME_MACRO:
            continue
        if token.startswith('#'):
            continue
        if ord(token) < 32:
            continue
        key = utf8key(token)
        if key not in font.mapping:
            raise AssertionError(('missing width mapping', token, f'U+{ord(token):04X}'))
        total += width_fn(font, token)
    return total
OPEN_PUNCT = set('「『（《【“‘')
CLOSE_PUNCT = set('，。！？；：、」』）》】）…”’')
PREFERRED_BREAK_AFTER = set('，。！？；：、 ')

def soft_wrap_line(line: str, font, limit: float, dictionary: bool=False) -> list[str]:
    tokens = re.findall('#Name\\[1\\]|#[A-Za-z]+\\[[^\\]]*\\]|#[A-Za-z]+|[\\s\\S]', line)
    width_fn = dictionary_glyph_width if dictionary else glyph_width
    widths = []
    for token in tokens:
        if token == NAME_MACRO:
            widths.append(sum((width_fn(font, char) for char in '菲奥娜')))
        elif token.startswith('#') or ord(token) < 32:
            widths.append(0.0)
        else:
            widths.append(width_fn(font, token))
    result: list[str] = []
    start = 0
    while start < len(tokens):
        stop = start
        width = 0.0
        while stop < len(tokens) and width + widths[stop] <= limit + 1e-06:
            width += widths[stop]
            stop += 1
        if stop == len(tokens):
            result.append(''.join(tokens[start:stop]))
            break
        assert stop > start, (line, tokens[start], widths[start], limit)
        candidates = list(range(start + 1, stop + 1))
        safe = [cut for cut in candidates if not (cut < len(tokens) and tokens[cut] in CLOSE_PUNCT) and (not (cut > start and tokens[cut - 1] in OPEN_PUNCT))]
        if safe:
            preferred = [cut for cut in safe if tokens[cut - 1] in PREFERRED_BREAK_AFTER]
            cut = preferred[-1] if preferred else safe[-1]
        else:
            cut = stop
        result.append(''.join(tokens[start:cut]))
        start = cut
    assert ''.join(result) == line
    return result

def fit_text(text: str, font, limit: float, dictionary: bool=False) -> tuple[str, list[dict]]:
    lines = text.split('#n')
    changed = []
    result_lines = []
    for index, line in enumerate(lines):
        width = line_width(line, font, dictionary)
        if width > limit + 1e-06:
            wrapped = soft_wrap_line(line, font, limit, dictionary)
            assert len(wrapped) > 1
            changed.append({'source_line_index': index, 'before': line, 'before_width': width, 'after': wrapped, 'after_widths': [line_width(item, font, dictionary) for item in wrapped]})
            result_lines.extend(wrapped)
        else:
            result_lines.append(line)
    return ('#n'.join(result_lines), changed)

def alter_script_layout(script_edits: dict[str, dict[int, tuple[str, str]]], script_rows: dict[str, list[tuple[int, str, int, str, bool]]], msgfont, layout_report: list[dict]) -> Counter:
    metrics = Counter()
    for member, rows in script_rows.items():
        edits = script_edits.get(member, {})
        for off, role, ident, before, _boundary in rows:
            if role != 'TEXT' or KANA.search(before):
                continue
            current = edits.get(off + 56, (before, normalized(before)))[1]
            fitted, wrapping = fit_text(current, msgfont, 1560.0)
            metrics['dialogue_rows_measured'] += 1
            metrics['dialogue_lines_before'] += current.count('#n') + 1
            metrics['dialogue_lines_after'] += fitted.count('#n') + 1
            if wrapping:
                assert fitted.replace('#n', '') == current.replace('#n', '')
                edits[off + 56] = (before, fitted)
                layout_report.append({'member': member, 'id': ident, 'role': role, 'before': current, 'after': fitted, 'wrapped_lines': wrapping})
                metrics['dialogue_rows_soft_wrapped'] += 1
                metrics['dialogue_soft_wraps'] += sum((len(item['after']) - 1 for item in wrapping))
            elif current != before:
                edits[off + 56] = (before, current)
            metrics['dialogue_max_width'] = max(metrics['dialogue_max_width'], max((line_width(line, msgfont) for line in fitted.split('#n'))))
        if edits:
            script_edits[member] = edits
    return metrics

def alter_glossary_layout(data_archive: CPK, data_output: dict[str, bytes], msgfont, report: list[dict]) -> Counter:
    metrics = Counter()
    for member in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
        archive = data_output.get(member)
        if archive is None:
            archive = data_archive.raw(read_entry_map(data_archive)[member])
        rows = read_glossary(archive)
        values = {}
        for row in rows:
            if KANA.search(row['definition']):
                continue
            before = row['definition']
            fitted, wrapping = fit_text(before, msgfont, 776.0, dictionary=True)
            metrics['glossary_definitions_measured'] += 1
            metrics['glossary_lines_before'] += before.count('#n') + 1
            metrics['glossary_lines_after'] += fitted.count('#n') + 1
            metrics['glossary_max_width'] = max(metrics['glossary_max_width'], max((line_width(line, msgfont, dictionary=True) for line in fitted.split('#n'))))
            if wrapping:
                assert fitted.replace('#n', '') == before.replace('#n', '')
                assert len(fitted.encode('utf-8')) < 698
                values[row['index'], 'definition'] = fitted
                report.append({'member': member, 'id': row['id'], 'field': 'definition', 'before': before, 'after': fitted, 'wrapped_lines': wrapping})
                metrics['glossary_rows_soft_wrapped'] += 1
                metrics['glossary_soft_wraps'] += sum((len(item['after']) - 1 for item in wrapping))
        if values:
            rebuilt, count = rewrite_glossary(archive, values)
            assert count == len(values)
            data_output[member] = rebuilt
    return metrics

def build() -> None:
    assert not OUTPUT.exists(), OUTPUT
    assert sha_file(PATCH_DIR / PATCH_NAME) == PATCH_SHA256
    for path in (MSG_FONT, SYS_FONT, MSG_FALLBACK, SYS_FALLBACK):
        assert path.is_file(), path
    baseline_zip = PATCH_DIR / PATCH_NAME
    baseline_data = PREVIOUS_WORK / 'current_patch' / 'DATA.cpk'
    baseline_system = PREVIOUS_WORK / 'current_patch' / 'SYSTEM.cpk'
    with zipfile.ZipFile(baseline_zip) as archive:
        assert archive.testzip() is None
        members = set(archive.namelist())
        assert len(members) == len(archive.namelist())
        assert archive.read(PREFIX + 'DATA.cpk') == baseline_data.read_bytes()
        assert archive.read(PREFIX + 'SYSTEM.cpk') == baseline_system.read_bytes()
    data_archive = CPK(str(baseline_data))
    system_archive = CPK(str(baseline_system))
    build_root = WORK / 'build'
    build_root.mkdir(parents=True, exist_ok=True)
    try:
        ledger: list[dict] = []
        changed_counts = Counter()
        localized_strings: list[tuple[str, str]] = []
        script_edits, script_stats, data_output = collect_script_edits(data_archive, build_root, ledger, changed_counts, localized_strings)
        table_output, table_stats = collect_table_edits(data_archive, ledger, changed_counts, localized_strings)
        data_output.update(table_output)
        script_rows: dict[str, list[tuple[int, str, int, str, bool]]] = {}
        with tempfile.TemporaryDirectory(prefix='bws_fontrevision_', dir=build_root) as temp_name:
            temp_root = Path(temp_name)
            for member, entry in read_entry_map(data_archive).items():
                upper = member.upper()
                if not upper.startswith(('SCRIPT/', 'SCRIPT_FD/')) or not upper.endswith('.DAT'):
                    continue
                if Path(member).name.upper() in REWRITE_EXCLUDED_SCRIPT_BASENAMES:
                    continue
                if Path(member).name.upper() == '1100.DAT' and member != VISIBLE_FD_UNLOCK_SCRIPT:
                    continue
                raw = data_archive.raw(entry)
                if member in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'} or not raw.startswith(b'STCM2L'):
                    continue
                safe_name = re.sub('[^A-Za-z0-9_.-]', '_', member)
                path = temp_root / f'{safe_name}.bin'
                path.write_bytes(raw)
                script_rows[member] = scan(path)
        required = collect_required_characters(localized_strings)
        assert len(required) > 3000, len(required)
        assert any((char in required for char in ('爱', '诶', '没', '泪', '凉', '种', '声', '里', '说', '这', '长')))
        system_entries = read_entry_map(system_archive)
        msg_src = system_archive.raw(system_entries['window/font/msgfont.ffu'])
        sys_src = system_archive.raw(system_entries['window/font/sysfont.ffu'])
        msg_ffu, msg_info = raster_font(msg_src, MSG_FONT, MSG_FALLBACK, required, 'msgfont')
        sys_ffu, sys_info = raster_font(sys_src, SYS_FONT, SYS_FALLBACK, required, 'sysfont')
        msg_font = read_uf(msg_ffu)
        layout_report: list[dict] = []
        layout_stats = alter_script_layout(script_edits, script_rows, msg_font, layout_report)
        glossary_layout_report: list[dict] = []
        glossary_layout_stats = alter_glossary_layout(data_archive, data_output, msg_font, glossary_layout_report)
        baseline_entries = read_entry_map(data_archive)
        for member, values in script_edits.items():
            if not values:
                continue
            baseline_raw = data_archive.raw(baseline_entries[member])
            stats = Counter()
            rebuilt, _ = rewrite_stcm(baseline_raw, values, set(), stats)
            data_output[member] = rebuilt
            script_stats['script_commands'] += stats['commands']
            script_stats['relocated_references'] += stats['relocated_references']
            script_stats['byte_exact_undo_scripts'] += stats['byte_exact_undo_scripts']
        script_stats['changed_script_members_after_layout'] = sum((bool(values) for values in script_edits.values()))
        script_stats['changed_script_records_after_layout'] = sum((len(values) for values in script_edits.values()))
        assert script_stats['byte_exact_undo_scripts'] == script_stats['changed_script_members_after_layout']
        width_report = {'dialogue_limit_native': 1560, 'dictionary_definition_limit_native': 776, 'dialogue': dict(layout_stats), 'dictionary': dict(glossary_layout_stats), 'dialogue_overflow_after': [], 'dictionary_overflow_after': []}
        for member, rows in script_rows.items():
            values = script_edits.get(member, {})
            for off, role, ident, before, _boundary in rows:
                if role != 'TEXT' or KANA.search(before):
                    continue
                text = values.get(off + 56, (before, normalized(before)))[1]
                overflow = [{'line': line, 'width': line_width(line, msg_font)} for line in text.split('#n') if line_width(line, msg_font) > 1560.0 + 1e-06]
                if overflow:
                    width_report['dialogue_overflow_after'].append({'member': member, 'id': ident, 'lines': overflow})
        for member in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
            entry = read_entry_map(data_archive)[member]
            raw = data_output.get(member, data_archive.raw(entry))
            for row in read_glossary(raw):
                if KANA.search(row['definition']):
                    continue
                overflow = [{'line': line, 'width': line_width(line, msg_font, True)} for line in row['definition'].split('#n') if line_width(line, msg_font, True) > 776.0 + 1e-06]
                if overflow:
                    width_report['dictionary_overflow_after'].append({'member': member, 'id': row['id'], 'lines': overflow})
        assert not width_report['dialogue_overflow_after'], width_report['dialogue_overflow_after'][:3]
        assert not width_report['dictionary_overflow_after'], width_report['dictionary_overflow_after'][:3]
        data_paths = cpk_member_replacements(baseline_data, build_root, data_output, 'DATA.cpk')
        system_output = {'window/font/msgfont.ffu': msg_ffu, 'window/font/sysfont.ffu': sys_ffu}
        system_paths = cpk_member_replacements(baseline_system, build_root, system_output, 'SYSTEM.cpk')
        from build_bws_patch import repack as repack_cpk
        rebuilt_root = build_root / 'cpk'
        rebuilt_root.mkdir(parents=True, exist_ok=True)
        data_target = rebuilt_root / 'DATA.cpk'
        system_target = rebuilt_root / 'SYSTEM.cpk'
        data_result = repack_cpk(baseline_data, data_target, {member: path.read_bytes() for member, path in data_paths.items()})
        system_result = repack_cpk(baseline_system, system_target, {member: path.read_bytes() for member, path in system_paths.items()})
        text_after = []
        data_check = CPK(str(data_target))
        try:
            entries = read_entry_map(data_check)
            for member, entry in entries.items():
                upper = member.upper()
                if not upper.startswith(('SCRIPT/', 'SCRIPT_FD/')) or not upper.endswith('.DAT'):
                    continue
                if Path(member).name.upper() in REWRITE_EXCLUDED_SCRIPT_BASENAMES:
                    continue
                if Path(member).name.upper() == '1100.DAT' and member != VISIBLE_FD_UNLOCK_SCRIPT:
                    continue
                raw = data_check.raw(entry)
                if member in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'}:
                    for row in read_glossary(raw):
                        for field in ('term', 'definition'):
                            if not KANA.search(row[field]):
                                text_after.append((member, row[field]))
                    continue
                if not raw.startswith(b'STCM2L'):
                    continue
                path = build_root / 'readback' / (re.sub('[^A-Za-z0-9_.-]', '_', member) + '.bin')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                for _off, role, _ident, text, _boundary in scan(path):
                    if role in {'TEXT', 'NAME', 'TITLE', 'OPTION'} and (not KANA.search(text)):
                        text_after.append((member, text))
            for member in DISPLAY_TABLES:
                for row in read_gstl(data_check.raw(entries[member]))['rows']:
                    if 'IDS_NAME_NG_WORD' not in row['key'] and (not KANA.search(row['value'])):
                        text_after.append((member, row['value']))
            for row in read_gbnl(data_check.raw(entries['DATABASE/dbSwitchTxt.gbin']))['values']:
                if not KANA.search(row['text']):
                    text_after.append(('DATABASE/dbSwitchTxt.gbin', row['text']))
        finally:
            data_check.f.close()
        assert {char for _, text in text_after for char in display_chars(text)} == required
        for old in NORMALIZED_OLD_CHARS:
            assert all((old not in text for _, text in text_after)), old
        system_check = CPK(str(system_target))
        try:
            sys_entries = read_entry_map(system_check)
            packaged_fonts = {label: read_uf(system_check.raw(sys_entries[f'window/font/{label}.ffu'])) for label in ('msgfont', 'sysfont')}
            for label, font in packaged_fonts.items():
                for char in required:
                    key = utf8key(char)
                    assert key in font.mapping, (label, char)
                    if char.isspace():
                        continue
                    width, height, pixels = font.glyphs[font.mapping[key]]
                    assert width > 0 and height == (37 if label == 'msgfont' else 45)
                    assert any(pixels), (label, char, f'U+{ord(char):04X}')
        finally:
            system_check.f.close()
        translated_char_counts = Counter()
        for _surface, text in text_after:
            translated_char_counts.update(display_chars(text))
        conversion_summary = {'unicode_character_counts_replaced': {f'U+{ord(old):04X} {old}': changed_counts[old] for old in sorted(NORMALIZED_OLD_CHARS, key=ord) if changed_counts[old]}, 'normalized_character_rows': len(ledger), 'normalized_character_occurrences': sum(changed_counts.values()), 'remaining_non_simplifiable_or_shared_forms': {f'U+{ord(char):04X} {char}': translated_char_counts[char] for char in sorted(FALLBACK_EXPECTED, key=ord) if translated_char_counts[char]}, 'fullwidth_space_codepoints': translated_char_counts[SPACE_CHAR], 'remaining_source_traditional_forms': {old: sum((text.count(old) for _, text in text_after)) for old in sorted(NORMALIZED_OLD_CHARS, key=ord)}}
        assert not any(conversion_summary['remaining_source_traditional_forms'].values())
        release_report = _ptp_config.value('text_mapping_86bac360a0')
        assert all((row['before'] != row['after'] for row in ledger))
        assert not OUTPUT.exists()
        with zipfile.ZipFile(OUTPUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.write(data_target, PREFIX + 'DATA.cpk')
            archive.write(system_target, PREFIX + 'SYSTEM.cpk')
            archive.writestr('安装说明.txt', f"BLACK WOLVES SAGA -Weiβ und Schwarz- 简体中文字体与字形修订补丁 v1.0.2\n适用标题 ID：{TARGET_ID}{_ptp_config.value('text_data_fbacba7ed6')}")
            archive.writestr('修订报告.json', json.dumps(release_report, ensure_ascii=False, indent=2) + '\n')
            archive.writestr('SHA256SUMS.txt', ''.join((f'{sha_file(path)}  {path_name}\n' for path, path_name in ((data_target, PREFIX + 'DATA.cpk'), (system_target, PREFIX + 'SYSTEM.cpk')))))
            archive.write(FONT_ROOT / '文鼎PL简报宋' / 'ARPHICPL.TXT', '字体许可/文鼎PL简报宋_ARPHICPL.txt')
            archive.write(FONT_ROOT / '寒蝉锦书宋' / 'LICENSE.txt', '字体许可/寒蝉锦书宋_LICENSE.txt')
            archive.write(FONT_ROOT / 'source-han-serif' / 'LICENSE.txt', '字体许可/思源宋体_LICENSE.txt')
            source_doc = FONT_ROOT / 'BWS_FONT_SOURCES.md'
            if source_doc.is_file():
                archive.write(source_doc, '字体来源与授权说明.md')
        release_report['archive'] = str(OUTPUT)
        release_report['archive_bytes'] = OUTPUT.stat().st_size
        release_report['archive_sha256'] = sha_file(OUTPUT)
        (WORK / 'revision_report.json').write_text(json.dumps(release_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (WORK / 'text_conversion_ledger.json').write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'archive': str(OUTPUT), 'bytes': OUTPUT.stat().st_size, 'sha256': release_report['archive_sha256'], 'text_changes': conversion_summary, 'script_rewrite': dict(script_stats), 'table_rewrite': dict(table_stats), 'layout_validation': width_report, 'fonts': {'msgfont': msg_info, 'sysfont': sys_info}, 'cpk': release_report['cpk']}, ensure_ascii=True, indent=2))
    finally:
        data_archive.f.close()
        system_archive.f.close()
if __name__ == '__main__':
    import struct
    build()
