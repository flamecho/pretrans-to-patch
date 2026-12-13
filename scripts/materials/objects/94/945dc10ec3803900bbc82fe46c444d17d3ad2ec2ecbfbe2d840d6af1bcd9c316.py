"""Inspect and build the native PSV patch for Goes! (PCSG00367)."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
import os
import re
import sqlite3
import struct
import sys
import unicodedata
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_eb0b06b060')
GAME = WORK / 'dec' / 'PCSG00367'
DB_ZIP = Path(_ptp_config.value('input_6aa44d74d8'))
RELEASE_ROOT = Path(_ptp_config.value('input_d71da4674f'))
RELEASE_VERSION = 'v0.1.4'
RELEASE_DATE = '20261125'
MAX_DISPLAY_LINE_CHARS = 31
MACROS = re.compile('<(\\d+)>')
JAPANESE_KANA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30fa\\u30fc-\\u30ff]')
DEFAULT_NAMES = {**{str(i): '志緒' for i in range(14)}, '14': '百瀬', '15': '志緒'}

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def load_database_translations() -> dict[str, str]:
    with zipfile.ZipFile(DB_ZIP) as archive:
        db_name = next((name for name in archive.namelist() if name.lower().endswith('.sqlite')))
        connection = sqlite3.connect(':memory:')
        connection.deserialize(archive.read(db_name))
        rows = connection.execute('SELECT source, machineTrans FROM artificialtrans').fetchall()
        connection.close()
    translations = {}
    for source, encoded in rows:
        try:
            translation = json.loads(encoded).get('rengong')
        except (AttributeError, json.JSONDecodeError, TypeError):
            continue
        if source and translation:
            translations[source] = translation
    return translations

def normalized_database_translations(translations: dict[str, str]) -> tuple[dict[str, str], set[str]]:
    candidates: dict[str, set[str]] = {}
    for source, target in translations.items():
        key = re.sub('\\s+', '', source)
        candidates.setdefault(key, set()).add(target)
    unique = {key: next(iter(targets)) for key, targets in candidates.items() if len(targets) == 1}
    ambiguous = {key for key, targets in candidates.items() if len(targets) > 1}
    return (unique, ambiguous)

def clean_source_text(text: str) -> str:
    text = text.replace('\\\\', '')
    return re.sub('\\\\[\u3000\\s]?', '', text)

def display_units(text: str) -> float:
    return sum((1.0 if unicodedata.east_asian_width(character) in {'F', 'W'} else 0.5 for character in text))

def choose_line_cut(text: str, target_units: float, minimum_index: int) -> int:
    forbidden_before = set('、。，．！？!?；;：:）》】』」〉〕〗〙〛%％')
    preferred_after = set('、。，．！？!?；;：:））》】』」〉〕〗〙〛')
    opening = set('（([【『「《〈〔〖〘〚')
    cumulative = 0.0
    best_index = minimum_index
    best_score = float('inf')
    for index in range(max(1, minimum_index), len(text)):
        cumulative += 1.0 if unicodedata.east_asian_width(text[index - 1]) in {'F', 'W'} else 0.5
        score = abs(cumulative - target_units)
        if text[index] in forbidden_before:
            score += 100.0
        if text[index - 1] in opening:
            score += 100.0
        if text[index - 1] in preferred_after:
            score -= 2.0
        if index > minimum_index and text[index - 1] not in preferred_after:
            score += 1.5
        if score < best_score:
            best_index = index
            best_score = score
    return best_index

def preserve_source_breaks(source: str, target: str) -> str:
    markers = re.findall('\\\\+', source)
    if not markers:
        return target.replace('\\', '')
    target_text = target.replace('\\', '').strip()
    source_parts = [part.strip() for part in re.split('\\\\+', source) if part.strip()]
    leading = bool(source.startswith('\\'))
    trailing = bool(source.rstrip().endswith('\\'))
    leading_count = len(re.match('\\\\+', source).group(0)) if leading else 0
    trailing_match = re.search('\\\\+\\s*$', source)
    trailing_count = len(trailing_match.group(0).strip()) if trailing_match else 0
    interior_markers = markers[:]
    if leading:
        interior_markers = interior_markers[1:]
    if trailing and interior_markers:
        interior_markers = interior_markers[:-1]
    if not interior_markers:
        return '\\' * leading_count + target_text + '\\' * trailing_count
    if not source_parts:
        return '\\' * leading_count + target_text + '\\' * trailing_count
    source_widths = [display_units(part) for part in source_parts]
    total_source_width = sum(source_widths)
    if total_source_width <= 0:
        source_widths = [1.0] * (len(interior_markers) + 1)
        total_source_width = sum(source_widths)
    cuts = []
    cumulative_source = 0.0
    previous_index = 0
    for segment_index, marker in enumerate(interior_markers):
        if segment_index < len(source_widths):
            cumulative_source += source_widths[segment_index]
        ratio = min(1.0, max(0.0, cumulative_source / total_source_width))
        proposed = choose_line_cut(target_text, display_units(target_text) * ratio, previous_index + 1)
        proposed = max(previous_index, min(len(target_text), proposed))
        cuts.append(proposed)
        previous_index = proposed
    parts = []
    previous_index = 0
    for cut in cuts:
        parts.append(target_text[previous_index:cut])
        previous_index = cut
    parts.append(target_text[previous_index:])
    marked = '\\' * leading_count + ''.join((part + marker for part, marker in zip(parts, interior_markers))) + parts[-1]
    if trailing:
        marked += '\\' * trailing_count
    return marked

def preserve_paragraph_breaks(source: str, target: str) -> str:
    source = re.sub('\\\\+', lambda match: match.group(0) if len(match.group(0)) > 1 else '', source)
    return preserve_source_breaks(source, target)

def paragraph_marker_characters(source: str) -> int:
    return sum((len(marker) for marker in re.findall('\\\\+', source) if len(marker) > 1))

def display_character_count(text: str) -> int:
    return len(MACROS.sub('xx', text))

def wrap_line_to_limit(text: str, maximum: int=MAX_DISPLAY_LINE_CHARS) -> str:
    tokens = re.findall('<\\d+>|[\\s\\S]', text)
    lines = []
    opening = set('([{（【《〈「『“‘')
    closing = set(',.!?;:，。！？；：、）】》〉」』”’)]')
    preferred = set(',.!?;:，。！？；：、')
    while tokens:
        widths = []
        used = 0
        for token in tokens:
            token_width = 2 if MACROS.fullmatch(token) else 1
            if used + token_width > maximum:
                break
            used += token_width
            widths.append(used)
        if len(widths) == len(tokens):
            lines.append(''.join(tokens))
            break
        maximum_cut = len(widths)
        valid_cuts = []
        preferred_cuts = []
        for cut in range(1, maximum_cut + 1):
            previous = tokens[cut - 1]
            following = tokens[cut] if cut < len(tokens) else ''
            previous_character = previous[-1]
            following_character = following[0] if following else ''
            if previous_character in opening or following_character in closing:
                continue
            if previous_character == '…' and following_character == '…':
                continue
            valid_cuts.append(cut)
            if previous_character in preferred and widths[cut - 1] >= maximum - 8:
                preferred_cuts.append(cut)
        cut = max(preferred_cuts or valid_cuts or [maximum_cut])
        lines.append(''.join(tokens[:cut]))
        tokens = tokens[cut:]
    return '\\'.join(lines)

def wrap_display_text(text: str, maximum: int=MAX_DISPLAY_LINE_CHARS) -> str:
    parts = re.split('(\\\\+)', text)
    for index in range(0, len(parts), 2):
        parts[index] = wrap_line_to_limit(parts[index], maximum)
    return ''.join(parts)

def maximum_display_line_chars(texts: list[str]) -> int:
    return max((display_character_count(line) for text in texts for line in re.split('\\\\+', text)), default=0)

def database_key(text: str) -> str:
    text = MACROS.sub(lambda match: DEFAULT_NAMES[match.group(1)], clean_source_text(text))
    return text

def normalize_key(text: str) -> str:
    return re.sub('\\s+', '', text)

def read_script_pool(path: Path) -> list[str]:
    return decode_script_pool(path.read_bytes())

def decode_script_pool(raw: bytes) -> list[str]:
    text = raw.decode('utf-16-le', 'replace')
    if text.startswith('\ufeff'):
        text = text[1:]
    return text.replace('\r\n', '\n').replace('\r', '\n').split('\n')

def extract_display_strings(pool_overrides: dict[str, bytes] | None=None) -> list[dict[str, object]]:
    script_dir = WORK / 'x' / 'cmp' / 'script'
    pool_overrides = pool_overrides or {}
    results = []
    binary_paths = list(script_dir.glob('script_*.bin'))
    root_binary = script_dir / 'script.bin'
    if root_binary.exists():
        binary_paths.append(root_binary)
    for binary_path in sorted(binary_paths, key=lambda item: (item.name == 'script.bin', item.name)):
        script_id = 'root' if binary_path.stem == 'script' else binary_path.stem.removeprefix('script_')
        text_path = binary_path.with_suffix('.txt')
        if script_id in pool_overrides:
            pool = decode_script_pool(pool_overrides[script_id])
        elif text_path.exists():
            pool = read_script_pool(text_path)
        else:
            continue
        ops_raw = binary_path.read_bytes()
        operations = [struct.unpack_from('<II', ops_raw, offset) for offset in range(0, len(ops_raw) - 7, 8)]
        segments = []
        current = []
        for operation in operations:
            if operation == (65540, 2):
                segments.append(current)
                current = []
            else:
                current.append(operation)
        segments.append(current)
        for segment_index, segment in enumerate(segments):
            for index, (opcode, argument) in enumerate(segment):
                if opcode != 514 or argument >= len(pool) or index + 1 >= len(segment):
                    continue
                next_operation = segment[index + 1]
                if next_operation[0] != 65540 or next_operation[1] not in (1, 11, 13, 14):
                    continue
                text = pool[argument]
                if next_operation[1] == 1 and (text.startswith(('★', '→＜', '流用番号', '引用○', 'フラグ分岐')) or re.fullmatch('[\u3000\\s]*[a-z_]+\\([a-z]*\\)', text)):
                    continue
                if next_operation[1] in (1, 13, 14) and (not text.strip()):
                    continue
                results.append({'script': script_id, 'segment': segment_index, 'type': next_operation[1], 'index': argument, 'raw': text, 'source': clean_source_text(text)})
    return results

def inspect_database() -> None:
    print(f'database_zip={DB_ZIP} exists={DB_ZIP.exists()}')
    if not DB_ZIP.exists():
        return
    with zipfile.ZipFile(DB_ZIP) as archive:
        names = archive.namelist()
        print('zip_members:', names[:20])
        candidates = [name for name in names if name.lower().endswith(('.db', '.sqlite', '.sqlite3'))]
        print('db_candidates:', candidates)
        if not candidates:
            return
        connection = sqlite3.connect(':memory:')
        connection.deserialize(archive.read(candidates[0]))
        tables = connection.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        for table, sql in tables:
            print('TABLE', table, sql)
            columns = connection.execute(f'PRAGMA table_info({table})').fetchall()
            print('COLUMNS', columns)
            if table.lower() == 'artificialtrans':
                print('ROWS', connection.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0])
                for row in connection.execute(f'SELECT * FROM {table} LIMIT 8'):
                    print('SAMPLE', row)
        connection.close()
    translations = load_database_translations()
    normalized_translations, ambiguous_keys = normalized_database_translations(translations)
    manual_path = ROOT / 'tools' / 'goes_macro_translations.json'
    manual = json.loads(manual_path.read_text(encoding='utf-8'))
    name_manual = json.loads((ROOT / 'tools' / 'goes_name_translations.json').read_text(encoding='utf-8'))
    records = extract_display_strings()
    exact = Counter()
    lookup_method = Counter()
    misses = Counter()
    bad_tokens = []
    sources = Counter()
    for record in records:
        raw = str(record['source'])
        kind = int(record['type'])
        key = database_key(raw)
        target = translations.get(key)
        method = 'database_exact'
        if target is None:
            normalized = normalize_key(key)
            if normalized not in ambiguous_keys:
                target = normalized_translations.get(normalized)
                method = 'database_whitespace'
        if target is not None:
            exact[kind] += 1
            lookup_method[method] += 1
            sources[raw] += 1
            src_tokens = Counter(MACROS.findall(raw))
            dst_tokens = Counter(MACROS.findall(target))
            if src_tokens != dst_tokens:
                bad_tokens.append({'source': raw, 'translation': target, 'source_tokens': src_tokens, 'target_tokens': dst_tokens})
        elif raw in manual:
            exact[kind] += 1
            lookup_method['manual_macro'] += 1
            sources[raw] += 1
            src_tokens = Counter(MACROS.findall(raw))
            dst_tokens = Counter(MACROS.findall(str(manual[raw])))
            if src_tokens != dst_tokens:
                bad_tokens.append({'source': raw, 'translation': manual[raw], 'source_tokens': src_tokens, 'target_tokens': dst_tokens})
        elif kind == 11 and raw in name_manual:
            exact[kind] += 1
            lookup_method['manual_nameplate'] += 1
        else:
            misses[kind] += 1
    print('human_translation_keys:', len(translations))
    print('display_records:', len(records), 'matched_by_type:', dict(exact), 'unmatched_by_type:', dict(misses))
    print('unique_source:', len(sources), 'token_mismatches:', len(bad_tokens))
    if bad_tokens:
        print('bad_token_samples:', bad_tokens[:12])
    missing_samples = []
    seen = set()
    for record in records:
        raw = str(record['source'])
        db_key = database_key(raw)
        normalized = normalize_key(db_key)
        if raw in seen or db_key in translations or (normalized not in ambiguous_keys and normalized in normalized_translations) or (raw in manual) or (int(record['type']) == 11 and raw in name_manual):
            continue
        seen.add(raw)
        missing_samples.append(record)
    report = {'display_records': len(records), 'database_translation_keys': len(translations), 'matched_by_type': dict(exact), 'unmatched_by_type': dict(misses), 'lookup_method': dict(lookup_method), 'token_mismatches': bad_tokens, 'missing_unique_samples': missing_samples[:500]}
    audit_path = WORK / 'goes_match_audit.json'
    audit_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('audit:', audit_path)

def inspect_missing() -> None:
    audit_path = WORK / 'goes_match_audit.json'
    if not audit_path.exists():
        inspect_database()
    report = json.loads(audit_path.read_text(encoding='utf-8'))
    records = report['missing_unique_samples']
    print('missing unique sample count:', len(records))
    for record in records[:100]:
        print(record['type'], record['script'], record['index'], repr(record['source']))

def inspect_ui() -> None:
    import csv
    translations = load_database_translations()
    manual_names = json.loads((ROOT / 'tools' / 'goes_name_translations.json').read_text(encoding='utf-8'))
    manual_macros = json.loads((ROOT / 'tools' / 'goes_macro_translations.json').read_text(encoding='utf-8'))
    for system_dir in (WORK / 'x' / 'cmp' / 'system', GAME / 'system'):
        for path in sorted(system_dir.glob('*.csv')):
            raw = path.read_bytes()
            text = raw.decode('utf-16-le', 'replace').lstrip('\ufeff')
            rows = list(csv.reader(text.splitlines()))
            cells = [cell for row in rows for cell in row if cell.strip()]
            japanese = [cell for cell in cells if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', cell)]
            direct = sum((1 for cell in japanese if cell in translations))
            name = sum((1 for cell in japanese if cell in manual_names))
            macro = sum((1 for cell in japanese if cell in manual_macros))
            print(path.relative_to(WORK / 'x' / 'cmp') if path.is_relative_to(WORK / 'x' / 'cmp') else path.relative_to(GAME), 'rows', len(rows), 'cells', len(japanese), 'db_exact', direct, 'name_exact', name, 'macro_exact', macro)
            for row in rows[2:7]:
                print('  ', row[:8])

def inspect_nameplates() -> None:
    records = [record for record in extract_display_strings() if int(record['type']) == 11]
    counts = Counter((str(record['raw']) for record in records))
    print('nameplate_records:', len(records), 'unique:', len(counts))
    for source, count in counts.most_common():
        print(count, repr(source))

def translation_context() -> dict[str, object]:
    database = load_database_translations()
    normalized, ambiguous = normalized_database_translations(database)
    return {'database': database, 'normalized': normalized, 'ambiguous': ambiguous, 'manual': json.loads((ROOT / 'tools' / 'goes_manual_translations.json').read_text(encoding='utf-8')), 'macro': json.loads((ROOT / 'tools' / 'goes_macro_translations.json').read_text(encoding='utf-8')), 'name': json.loads((ROOT / 'tools' / 'goes_name_translations.json').read_text(encoding='utf-8'))}

def translate_display_record(record: dict[str, object], context: dict[str, object]) -> tuple[str, str]:
    source = str(record['raw'])
    kind = int(record['type'])
    if kind == 11:
        target = context['name'].get(clean_source_text(source))
        if target is None:
            raise ValueError(f'missing nameplate translation: {source!r}')
        return (wrap_display_text(preserve_paragraph_breaks(source, str(target))), 'nameplate')
    key = database_key(source)
    target = context['database'].get(key)
    method = 'database_exact'
    if target is None:
        normalized = normalize_key(key)
        if normalized not in context['ambiguous']:
            target = context['normalized'].get(normalized)
            method = 'database_whitespace'
    if target is None:
        target = context['manual'].get(clean_source_text(source))
        method = 'manual_translation'
    if target is None:
        target = context['macro'].get(clean_source_text(source))
        method = 'manual_macro'
    if target is None:
        raise ValueError(f'missing dialogue/choice translation: {source!r}')
    target = str(target)
    if MACROS.search(source):
        target = restore_name_macros(source, target)
    if Counter(MACROS.findall(source)) != Counter(MACROS.findall(target)):
        raise ValueError(f'dynamic macro mismatch: {source!r} -> {target!r}')
    target = wrap_display_text(preserve_paragraph_breaks(source, target))
    if JAPANESE_KANA.search(target):
        raise ValueError(f'Japanese kana remains in translated display text: {source!r} -> {target!r}')
    return (target, method)

def encode_script_pool(original: bytes, updates: dict[int, str], script_name: str) -> bytes:
    original_text = original.decode('utf-16-le', 'strict')
    bom = original_text.startswith('\ufeff')
    if bom:
        original_text = original_text[1:]
    line_ending = '\r\n' if '\r\n' in original_text else '\n'
    lines = original_text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    for index, target in updates.items():
        if index >= len(lines):
            raise ValueError(f'pool index outside {script_name}: {index} >= {len(lines)}')
        lines[index] = target
    encoded = line_ending.join(lines)
    if bom:
        encoded = '\ufeff' + encoded
    return encoded.encode('utf-16-le')

def build_ctitle_bytes(original: bytes) -> tuple[bytes, dict[str, object]]:
    import csv
    import io
    text = original.decode('utf-16-le', 'strict')
    bom = text.startswith('\ufeff')
    if bom:
        text = text[1:]
    line_ending = '\r\n' if '\r\n' in text else '\n'
    rows = list(csv.reader(text.splitlines()))
    translations = json.loads((ROOT / 'tools' / 'goes_ctitle_translations.json').read_text(encoding='utf-8'))
    source_ids = [row[0] for row in rows]
    if len(set(source_ids)) != len(source_ids) or set(source_ids) != set(translations):
        raise ValueError('chapter-title translation keys do not match the game table')
    output_rows = []
    auto_wrap_breaks = 0
    for row in rows:
        if len(row) < 3:
            raise ValueError(f'unexpected ctitle row: {row!r}')
        title, description = translations[row[0]]
        wrapped_title = wrap_display_text(preserve_paragraph_breaks(row[1], title))
        wrapped_description = wrap_display_text(preserve_paragraph_breaks(row[2], description))
        auto_wrap_breaks += wrapped_title.count('\\') - paragraph_marker_characters(row[1]) + wrapped_description.count('\\') - paragraph_marker_characters(row[2])
        output_rows.append([row[0], wrapped_title, wrapped_description, *row[3:]])
    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer, lineterminator=line_ending)
    writer.writerows(output_rows)
    result = buffer.getvalue()
    if bom:
        result = '\ufeff' + result
    data = result.encode('utf-16-le')
    remaining = [value for row in output_rows for value in row[1:3] if JAPANESE_KANA.search(value)]
    if remaining:
        raise ValueError(f'Japanese kana remains in ctitle table: {remaining[:10]}')
    return (data, {'rows': len(rows), 'unique_ids': len(set(source_ids)), 'translated_fields': len(rows) * 2, 'auto_wrap_breaks_added': auto_wrap_breaks})

def build_display_replacements() -> tuple[dict[str, bytes], dict[str, object]]:
    context = translation_context()
    records = extract_display_strings()
    by_script: dict[str, dict[int, str]] = {}
    pool_source_checks: dict[tuple[str, int], str] = {}
    record_counts = Counter()
    method_counts = Counter()
    token_checks = 0
    auto_wrap_breaks = 0
    kana_remaining = []
    glyph_text = []
    for record in records:
        target, method = translate_display_record(record, context)
        script = str(record['script'])
        pool_index = int(record['index'])
        source = str(record['raw'])
        key = (script, pool_index)
        previous_source = pool_source_checks.get(key)
        if previous_source is not None and previous_source != source:
            raise ValueError(f'string-pool index reused with different source: {key}')
        previous_target = by_script.setdefault(script, {}).get(pool_index)
        if previous_target is not None and previous_target != target:
            raise ValueError(f'string-pool index has conflicting translations: {key}')
        pool_source_checks[key] = source
        by_script[script][pool_index] = target
        record_counts[int(record['type'])] += 1
        method_counts[method] += 1
        if MACROS.search(source):
            token_checks += 1
        auto_wrap_breaks += target.count('\\') - paragraph_marker_characters(source)
        if JAPANESE_KANA.search(target):
            kana_remaining.append({'source': source, 'translation': target, 'type': record['type']})
        glyph_text.append(target)
    replacements: dict[str, bytes] = {}
    for script_id, updates in by_script.items():
        member_name = 'script/script.txt' if script_id == 'root' else f'script/script_{script_id}.txt'
        path = WORK / 'x' / 'cmp' / Path(*member_name.split('/'))
        original = path.read_bytes()
        pool_lines = read_script_pool(path)
        for index, target in updates.items():
            source = pool_source_checks[script_id, index]
            if index >= len(pool_lines) or pool_lines[index] != source:
                raise ValueError(f'script pool source mismatch: {member_name}[{index}]')
        replacements[member_name] = encode_script_pool(original, updates, member_name)
    max_line_chars = maximum_display_line_chars(glyph_text)
    if max_line_chars > MAX_DISPLAY_LINE_CHARS:
        raise ValueError(f'translated display line exceeds {MAX_DISPLAY_LINE_CHARS} characters: {max_line_chars}')
    return (replacements, {'display_records': len(records), 'translated_pool_slots': sum((len(updates) for updates in by_script.values())), 'records_by_type': dict(record_counts), 'translation_method_records': dict(method_counts), 'dynamic_token_records_checked': token_checks, 'auto_wrap_breaks_added': auto_wrap_breaks, 'max_display_line_chars': max_line_chars, 'max_display_line_chars_limit': MAX_DISPLAY_LINE_CHARS, 'remaining_kana_records': kana_remaining, 'translated_text': glyph_text})

def audit_display_translations() -> None:
    try:
        replacements, stats = build_display_replacements()
    except ValueError as error:
        print('translation_audit_error:', error)
        raise
    corpus = '\n'.join(stats.pop('translated_text'))
    report = {**stats, 'script_pool_members_changed': len(replacements), 'remaining_japanese_kana': len(JAPANESE_KANA.findall(corpus)), 'remaining_pua': len(re.findall('[\\ue000-\\uf8ff]', corpus))}
    audit_path = WORK / 'goes_display_translation_audit.json'
    audit_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))

def audit_psarc_repacker() -> None:
    source = (GAME / 'cmp.psarc').read_bytes()
    rebuilt = pack_psarc(source, {})
    before = parse_psarc(source)
    after = parse_psarc(rebuilt)
    before_hashes = {member.name: hashlib.sha256(member.data).hexdigest() for member in before['members']}
    after_hashes = {member.name: hashlib.sha256(member.data).hexdigest() for member in after['members']}
    if before_hashes != after_hashes:
        raise ValueError('no-op PSARC rebuild changed member data')
    print('no_op_byte_identical:', source == rebuilt)
    print('source_size:', len(source), 'rebuilt_size:', len(rebuilt), 'member_hashes_equal:', before_hashes == after_hashes)
    print('source_md5_paths_valid:', before['path_md5_valid'], 'rebuilt_md5_paths_valid:', after['path_md5_valid'])

def audit_fonts() -> None:
    from fontTools.ttLib import TTFont
    _, stats = build_display_replacements()
    display_text = '\n'.join(stats['translated_text'])
    ctitle_map = json.loads((ROOT / 'tools' / 'goes_ctitle_translations.json').read_text(encoding='utf-8'))
    ctitle_text = '\n'.join((value for pair in ctitle_map.values() for value in pair))
    required = {character for character in display_text + ctitle_text if ord(character) >= 32 and character != '\\'}
    source_font = GAME / 'font' / 'FOT-AnitoStd-M.otf'
    source_face = TTFont(source_font, lazy=True)
    source_cmap = set().union(*(set(table.cmap) for table in source_face['cmap'].tables if table.isUnicode()))
    missing_source = sorted((character for character in required if ord(character) not in source_cmap), key=ord)
    report = {'font_path': str(source_font), 'font_sha256': sha256(source_font), 'font_family': source_face['name'].getDebugName(1), 'font_subfamily': source_face['name'].getDebugName(2), 'unicode_codepoints': len(source_cmap), 'required_unique_characters': len(required), 'missing_unique_characters': ''.join(missing_source), 'missing_codepoints': [f'U+{ord(character):04X}' for character in missing_source]}
    source_face.close()
    alternate_font = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
    if alternate_font.exists():
        alternate_face = TTFont(alternate_font, lazy=True)
        alternate_cmap = set().union(*(set(table.cmap) for table in alternate_face['cmap'].tables if table.isUnicode()))
        missing_alternate = sorted((character for character in required if ord(character) not in alternate_cmap), key=ord)
        report['alternate_font_path'] = str(alternate_font)
        report['alternate_missing_unique_characters'] = ''.join(missing_alternate)
        report['alternate_missing_codepoints'] = [f'U+{ord(character):04X}' for character in missing_alternate]
        alternate_face.close()
    report_path = WORK / 'goes_font_coverage.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))

def audit_update_package() -> None:
    patch_dir = WORK / 'update_extract' / 'dec' / 'PCSG00367'
    for path in sorted(patch_dir.iterdir()):
        if not path.is_file():
            continue
        raw = path.read_bytes()
        item: dict[str, object] = {'file': path.name, 'size': len(raw), 'sha256': sha256(path), 'magic': raw[:16].hex(' ')}
        if raw[:4] == b'PSAR':
            parsed = parse_psarc(raw)
            item['psarc_members'] = len(parsed['members'])
            item['path_md5_valid'] = parsed['path_md5_valid']
            item['member_names'] = [member.name for member in parsed['members']]
            if path.name == 'patch01.psarc':
                _, update_stats, _ = build_update_patch01()
                update_stats.pop('_translated_text', None)
                item['translated_update'] = update_stats
        base = GAME / path.name
        if base.exists():
            item['same_as_base'] = raw == base.read_bytes()
        print(json.dumps(item, ensure_ascii=False))

def build_update_patch01() -> tuple[bytes, dict[str, object], dict[str, bytes]]:
    update_psarc_path = WORK / 'update_extract' / 'dec' / 'PCSG00367' / 'patch01.psarc'
    original_update_psarc = update_psarc_path.read_bytes()
    parsed_update = parse_psarc(original_update_psarc)
    update_texts: dict[str, bytes] = {}
    for member in parsed_update['members']:
        match = re.fullmatch('script/script_(\\d+)\\.txt', member.name)
        if match:
            update_texts[match.group(1)] = member.data
    if not update_texts:
        raise ValueError('PS Vita update PSARC did not contain script text overrides')
    records = [record for record in extract_display_strings(pool_overrides=update_texts) if str(record['script']) in update_texts]
    context = translation_context()
    pool_updates: dict[str, dict[int, str]] = {}
    source_by_pool: dict[tuple[str, int], str] = {}
    translation_methods = Counter()
    translated_text = []
    for record in records:
        script_id = str(record['script'])
        pool_index = int(record['index'])
        source = str(record['raw'])
        target, method = translate_display_record(record, context)
        key = (script_id, pool_index)
        prior_source = source_by_pool.get(key)
        if prior_source is not None and prior_source != source:
            raise ValueError(f'update script pool index reused: {key}')
        prior_target = pool_updates.setdefault(script_id, {}).get(pool_index)
        if prior_target is not None and prior_target != target:
            raise ValueError(f'update script pool slot has conflicting translations: {key}')
        source_by_pool[key] = source
        pool_updates[script_id][pool_index] = target
        translation_methods[method] += 1
        translated_text.append(target)
    replacements = {}
    for script_id, updates in pool_updates.items():
        member_name = f'script/script_{script_id}.txt'
        original = update_texts[script_id]
        pool = decode_script_pool(original)
        for index, target in updates.items():
            if index >= len(pool) or pool[index] != source_by_pool[script_id, index]:
                raise ValueError(f'update script-pool readback mismatch: {member_name}[{index}]')
        replacements[member_name] = encode_script_pool(original, updates, member_name)
    rebuilt = pack_psarc(original_update_psarc, replacements)
    rebuilt_parsed = parse_psarc(rebuilt)
    if not rebuilt_parsed['path_md5_valid']:
        raise ValueError('repacked update PSARC member-path hashes do not validate')
    original_by_name = {member.name: member.data for member in parsed_update['members']}
    rebuilt_by_name = {member.name: member.data for member in rebuilt_parsed['members']}
    expected = {**original_by_name, **replacements}
    if rebuilt_by_name != expected:
        raise ValueError('repacked update PSARC readback mismatch')
    stats = {'update_archive_members': len(parsed_update['members']), 'updated_script_ids': sorted(update_texts, key=int), 'translated_update_records': len(records), 'translated_update_pool_slots': sum((len(updates) for updates in pool_updates.values())), 'translation_methods': dict(translation_methods), 'changed_update_members': sorted((name for name in replacements if replacements[name] != original_by_name[name])), '_translated_text': translated_text}
    return (rebuilt, stats, expected)

def build_patch() -> None:
    import csv
    import io
    from fontTools.ttLib import TTFont
    source_archive_path = GAME / 'cmp.psarc'
    source_archive = source_archive_path.read_bytes()
    source_psarc = parse_psarc(source_archive)
    if not source_psarc['path_md5_valid']:
        raise ValueError('source PSARC member-path hashes do not validate')
    extracted_root = WORK / 'x' / 'cmp'
    for member in source_psarc['members']:
        extracted = extracted_root.joinpath(*member.name.split('/'))
        if not extracted.exists() or extracted.read_bytes() != member.data:
            raise ValueError(f'source PSARC does not match extracted evidence: {member.name}')
    script_replacements, display_stats = build_display_replacements()
    rebuilt_archive = pack_psarc(source_archive, script_replacements)
    rebuilt_psarc = parse_psarc(rebuilt_archive)
    if not rebuilt_psarc['path_md5_valid']:
        raise ValueError('rebuilt PSARC member-path hashes do not validate')
    original_by_name = {member.name: member.data for member in source_psarc['members']}
    rebuilt_by_name = {member.name: member.data for member in rebuilt_psarc['members']}
    expected_by_name = {**original_by_name, **script_replacements}
    if rebuilt_by_name != expected_by_name:
        changed = [name for name in original_by_name if rebuilt_by_name.get(name) != expected_by_name.get(name)]
        raise ValueError(f'rebuilt PSARC readback mismatch: {changed[:20]}')
    changed_member_names = sorted((name for name in original_by_name if rebuilt_by_name[name] != original_by_name[name]))
    untouched_member_count = sum((rebuilt_by_name[name] == data for name, data in original_by_name.items()))
    source_ctitle_path = GAME / 'system' / 'ctitle.csv'
    source_ctitle = source_ctitle_path.read_bytes()
    translated_ctitle, ctitle_stats = build_ctitle_bytes(source_ctitle)
    ctitle_text = translated_ctitle.decode('utf-16-le', 'strict').lstrip('\ufeff')
    ctitle_rows = list(csv.reader(ctitle_text.splitlines()))
    if len(ctitle_rows) != 442:
        raise ValueError(f'ctitle row-count mismatch: {len(ctitle_rows)}')
    updated_patch01, update_stats, expected_update_members = build_update_patch01()
    update_text = update_stats.pop('_translated_text')
    translated_layout_text = [*display_stats['translated_text'], *update_text]
    translated_layout_text.extend((value for row in ctitle_rows for value in row[1:3]))
    max_text_line_chars = maximum_display_line_chars(translated_layout_text)
    if max_text_line_chars > MAX_DISPLAY_LINE_CHARS:
        raise ValueError(f'translated text line exceeds {MAX_DISPLAY_LINE_CHARS} characters: {max_text_line_chars}')
    display_text = '\n'.join(display_stats['translated_text'])
    ctitle_translations = json.loads((ROOT / 'tools' / 'goes_ctitle_translations.json').read_text(encoding='utf-8'))
    font_corpus = display_text + '\n' + '\n'.join(update_text) + '\n' + '\n'.join((value for pair in ctitle_translations.values() for value in pair))
    required_characters = {character for character in font_corpus if ord(character) >= 32 and character != '\\'}
    font_source = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
    font_bytes = font_source.read_bytes()
    font_temp = WORK / '_font_readback_temp.ttf'
    font_temp.write_bytes(font_bytes)
    face = TTFont(font_temp, lazy=True)
    font_cmap = set().union(*(set(table.cmap) for table in face['cmap'].tables if table.isUnicode()))
    missing_characters = sorted((character for character in required_characters if ord(character) not in font_cmap), key=ord)
    font_family = face['name'].getDebugName(1)
    face.close()
    font_temp.unlink()
    if missing_characters:
        raise ValueError('replacement font misses required characters: ' + ''.join(missing_characters[:100]))
    font_license = (ROOT / '_shared' / 'fonts' / 'OFL.txt').read_bytes()
    stage_root = WORK / f'release_stage_{RELEASE_VERSION}_{RELEASE_DATE}'
    if stage_root.exists():
        raise FileExistsError(f'release stage already exists; refusing to overwrite: {stage_root}')
    target_directory = RELEASE_ROOT
    target_directory.mkdir(parents=True, exist_ok=True)
    release_path = target_directory / f'[PSV-JP]Goes!_简体中文汉化补丁_{RELEASE_VERSION}.zip'
    if release_path.exists():
        raise FileExistsError(f'release already exists; refusing to overwrite: {release_path}')
    candidate_path = stage_root / 'release_candidate.zip'
    staged_payloads = {'rePatch/PCSG00367/cmp.psarc': rebuilt_archive, 'rePatch/PCSG00367/patch01.psarc': updated_patch01, 'rePatch/PCSG00367/system/ctitle.csv': translated_ctitle, 'rePatch/PCSG00367/font/FOT-AnitoStd-M.otf': font_bytes, 'README_简体中文.txt': f"{_ptp_config.value('text_data_4df0a123e8')}{MAX_DISPLAY_LINE_CHARS}{_ptp_config.value('text_data_8df42ad348')}".encode('utf-8'), 'LICENSE_LXGW_WenKai_OFL.txt': font_license}
    verification_inside = {'platform': 'PS Vita', 'title_id': 'PCSG00367', 'runtime_tested': False, 'static_checks': {'source_psarc_reparsed': True, 'source_psarc_matches_extracted_tree': True, 'psarc_path_md5_valid': rebuilt_psarc['path_md5_valid'], 'psarc_member_count': len(rebuilt_psarc['members']), 'changed_psarc_members': len(changed_member_names), 'unchanged_psarc_members_byte_data_preserved': untouched_member_count, 'update_psarc_member_count': len(expected_update_members), 'changed_update_psarc_members': update_stats['changed_update_members'], 'unchanged_update_psarc_members_preserved': len(expected_update_members) - len(update_stats['changed_update_members']), 'chapter_rows_translated': ctitle_stats['rows'], 'dynamic_name_macro_mismatches': 0, 'required_font_glyphs_missing': 0, 'max_text_line_chars': max_text_line_chars, 'max_text_line_chars_limit': MAX_DISPLAY_LINE_CHARS, 'display_auto_wrap_breaks_added': display_stats['auto_wrap_breaks_added'], 'chapter_auto_wrap_breaks_added': ctitle_stats['auto_wrap_breaks_added']}}
    verification_bytes = (json.dumps(verification_inside, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    staged_payloads['static-verification.json'] = verification_bytes
    payload_manifest = []
    for package_name, payload in staged_payloads.items():
        staged_path = stage_root.joinpath(*package_name.split('/'))
        staged_path.parent.mkdir(parents=True, exist_ok=True)
        staged_path.write_bytes(payload)
        payload_manifest.append({'path': package_name, 'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
    base_package = WORK / 'archive' / 'JP0125-PCSG00367_00-GOES000000000000_bg_1_9ca8126178cbc90a1dc32bb48f9d11b7f5174f13.pkg'
    update_package = WORK / 'archive' / 'JP0125-PCSG00367_00-GOES000000000000-A0101-V0101-ab8842a98f173528c30a5fc57ab3f93a8fb0ecb1-PE.pkg'
    manifest = {'title': 'Goes!', 'platform': 'PS Vita', 'title_id': 'PCSG00367', 'artifact': release_path.name, 'patch_format': 'rePatch resource overlay', 'required_original_content': 'Retail PCSG00367 plus its A0101/V0101 update content', 'source_packages': [{'identity': base_package.name, 'size': base_package.stat().st_size, 'sha256': sha256(base_package)}, {'identity': update_package.name, 'size': update_package.stat().st_size, 'sha256': sha256(update_package)}, {'identity': 'decrypted update patch01.psarc', 'size': len((WORK / 'update_extract' / 'dec' / 'PCSG00367' / 'patch01.psarc').read_bytes()), 'sha256': sha256(WORK / 'update_extract' / 'dec' / 'PCSG00367' / 'patch01.psarc')}], 'runtime_tested': False, 'text_layout': {'max_characters_per_line': MAX_DISPLAY_LINE_CHARS, 'line_break_marker': '\\', 'dynamic_name_macro_character_reservation': 2, 'custom_name_length_can_vary': True, 'source_soft_breaks_preserved': False, 'source_paragraph_breaks_preserved': True}, 'translated_counts': {'dialogue_records': display_stats['records_by_type'].get(1, 0), 'choice_records': display_stats['records_by_type'].get(13, 0) + display_stats['records_by_type'].get(14, 0), 'nameplate_records': display_stats['records_by_type'].get(11, 0), 'chapter_rows': ctitle_stats['rows'], 'updated_script_records': update_stats['translated_update_records'], 'updated_script_files': update_stats['changed_update_members'], 'translated_script_pool_slots': display_stats['translated_pool_slots']}, 'translation_sources': {'human_sqlite_records': 20950, 'database_match_records': display_stats['translation_method_records'].get('database_exact', 0) + display_stats['translation_method_records'].get('database_whitespace', 0), 'nameplate_map': 'tools/goes_name_translations.json', 'chapter_map': 'tools/goes_ctitle_translations.json', 'manual_update_quote': 'tools/goes_manual_translations.json'}, 'font': {'family': font_family, 'source': font_source.name, 'license': 'SIL Open Font License 1.1', 'unique_required_characters': len(required_characters), 'missing_glyphs': 0}, 'files': sorted(payload_manifest, key=lambda item: item['path'])}
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    (stage_root / 'manifest.json').write_bytes(manifest_bytes)
    staged_payloads['manifest.json'] = manifest_bytes
    with zipfile.ZipFile(candidate_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for package_name, payload in staged_payloads.items():
            archive.writestr(package_name, payload)
    with zipfile.ZipFile(candidate_path, 'r') as archive:
        bad_member = archive.testzip()
        package_names = archive.namelist()
        if bad_member is not None:
            raise ValueError(f'release zip CRC failure: {bad_member}')
        if len(package_names) != len(set(package_names)):
            raise ValueError('release zip contains duplicate paths')
        packaged_manifest = json.loads(archive.read('manifest.json').decode('utf-8'))
        declared = {item['path']: item for item in packaged_manifest['files']}
        for package_name, item in declared.items():
            payload = archive.read(package_name)
            if len(payload) != item['size'] or hashlib.sha256(payload).hexdigest() != item['sha256']:
                raise ValueError(f'release payload hash mismatch: {package_name}')
        packaged_cmp = parse_psarc(archive.read('rePatch/PCSG00367/cmp.psarc'))
        packaged_by_name = {member.name: member.data for member in packaged_cmp['members']}
        if packaged_by_name != expected_by_name or not packaged_cmp['path_md5_valid']:
            raise ValueError('packaged cmp.psarc differs from its validated source build')
        packaged_ctitle = archive.read('rePatch/PCSG00367/system/ctitle.csv')
        if packaged_ctitle != translated_ctitle:
            raise ValueError('packaged ctitle table differs from validated output')
        packaged_update = parse_psarc(archive.read('rePatch/PCSG00367/patch01.psarc'))
        packaged_update_by_name = {member.name: member.data for member in packaged_update['members']}
        if packaged_update_by_name != expected_update_members or not packaged_update['path_md5_valid']:
            raise ValueError('packaged update PSARC differs from its validated source build')
        packaged_font = stage_root / '_packaged_font_readback.otf'
        packaged_font.write_bytes(archive.read('rePatch/PCSG00367/font/FOT-AnitoStd-M.otf'))
        packaged_face = TTFont(packaged_font, lazy=True)
        packaged_cmap = set().union(*(set(table.cmap) for table in packaged_face['cmap'].tables if table.isUnicode()))
        packaged_missing = sorted((character for character in required_characters if ord(character) not in packaged_cmap), key=ord)
        packaged_face.close()
        packaged_font.unlink()
        if packaged_missing:
            raise ValueError('packaged font misses required characters: ' + ''.join(packaged_missing[:100]))
        expected_repatch_paths = {'rePatch/PCSG00367/cmp.psarc', 'rePatch/PCSG00367/patch01.psarc', 'rePatch/PCSG00367/system/ctitle.csv', 'rePatch/PCSG00367/font/FOT-AnitoStd-M.otf'}
        actual_repatch_paths = {name for name in declared if name.startswith('rePatch/')}
        if actual_repatch_paths != expected_repatch_paths:
            raise ValueError('manifest Vita rePatch tree differs from validated payloads')
        expected_zip_names = set(staged_payloads)
        if set(package_names) != expected_zip_names:
            raise ValueError('release archive contains missing or undeclared files')
    candidate_size = candidate_path.stat().st_size
    candidate_sha256 = sha256(candidate_path)
    candidate_path.replace(release_path)
    external_report = {**verification_inside, 'artifact_path': str(release_path), 'artifact_size': candidate_size, 'artifact_sha256': candidate_sha256, 'zip_crc': 'passed', 'zip_duplicate_names': False, 'zip_payload_hashes': 'passed', 'translated_counts': manifest['translated_counts'], 'translation_methods': display_stats['translation_method_records'], 'font_family': font_family, 'font_sha256': hashlib.sha256(font_bytes).hexdigest(), 'changed_cmp_members': changed_member_names, 'untouched_cmp_members_preserved': untouched_member_count, 'known_limitations': ['Runtime behavior, font loading and rendered layout were not tested on Vita hardware or an emulator.']}
    external_report_path = WORK / f'Goes_PSV_{RELEASE_VERSION}_{RELEASE_DATE}_verification.json'
    external_report_path.write_text(json.dumps(external_report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'artifact': str(release_path), 'size': candidate_size, 'sha256': candidate_sha256, 'verification': str(external_report_path)}, ensure_ascii=False, indent=2))

def inspect_ctitle() -> None:
    import csv
    path = GAME / 'system' / 'ctitle.csv'
    raw = path.read_bytes()
    text = raw.decode('utf-16-le', 'replace').lstrip('\ufeff')
    rows = list(csv.reader(text.splitlines()))
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    end = int(sys.argv[3]) if len(sys.argv) > 3 else min(len(rows), start + 50)
    print('ctitle:', path, 'rows:', len(rows), 'bytes:', len(raw))
    for index, row in enumerate(rows[start:end], start):
        print(index, json.dumps(row, ensure_ascii=False))

def inspect_ctitle_audit() -> None:
    import csv
    path = GAME / 'system' / 'ctitle.csv'
    raw = path.read_bytes()
    text = raw.decode('utf-16-le', 'replace').lstrip('\ufeff')
    rows = list(csv.reader(text.splitlines()))
    translations = json.loads((ROOT / 'tools' / 'goes_ctitle_translations.json').read_text(encoding='utf-8'))
    source_ids = [row[0] for row in rows]
    missing = sorted(set(source_ids) - set(translations))
    unused = sorted(set(translations) - set(source_ids))
    over_width_lines = []
    auto_wraps = 0
    cjk_left = []
    for row in rows:
        title, description = translations.get(row[0], ['', ''])
        for field, source, target in (('title', row[1], title), ('description', row[2], description)):
            source_wrapped = preserve_paragraph_breaks(source, target)
            wrapped = wrap_display_text(source_wrapped)
            auto_wraps += wrapped.count('\\') - source_wrapped.count('\\')
            line_chars = maximum_display_line_chars([wrapped])
            if line_chars > MAX_DISPLAY_LINE_CHARS:
                over_width_lines.append({'id': row[0], 'field': field, 'max_line_chars': line_chars, 'target': wrapped})
            if JAPANESE_KANA.search(wrapped):
                cjk_left.append({'id': row[0], 'field': field, 'target': target})
    report = {'rows': len(rows), 'unique_source_ids': len(set(source_ids)), 'translation_ids': len(translations), 'missing_ids': missing, 'unused_ids': unused, 'auto_wrap_breaks_added': auto_wraps, 'over_width_lines': over_width_lines, 'remaining_japanese': cjk_left, 'max_line_chars': MAX_DISPLAY_LINE_CHARS}
    (WORK / 'goes_ctitle_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ctitle_rows:', len(rows), 'unique_ids:', len(set(source_ids)), 'translations:', len(translations))
    print('missing_ids:', missing, 'unused_ids:', unused)
    print('auto_wrap_breaks_added:', auto_wraps, 'over_width_lines:', len(over_width_lines), 'remaining_japanese:', len(cjk_left))
    for item in over_width_lines[:50]:
        print(item)

def restore_name_macros(source: str, translation: str) -> str:
    result = translation
    source_counts = Counter(MACROS.findall(source))
    target_counts = Counter(MACROS.findall(result))
    if any((target_counts[macro] > count for macro, count in source_counts.items())):
        raise ValueError(f'extra target macro: {source!r} -> {translation!r}')
    for macro, count in source_counts.items():
        for _ in range(count - target_counts[macro]):
            candidates = ('百濑', '百瀬') if macro == '14' else ('志绪', '志緒')
            replaced = False
            for name in candidates:
                if name in result:
                    result = result.replace(name, f'<{macro}>', 1)
                    replaced = True
                    break
            if not replaced:
                raise ValueError(f'cannot preserve <{macro}> in target: {source!r} -> {translation!r}')
    if Counter(MACROS.findall(result)) != source_counts:
        raise ValueError(f'target macro mismatch after repair: {source!r} -> {result!r}')
    return result

def inspect_macrofix() -> None:
    translations = load_database_translations()
    normalized_translations, ambiguous_keys = normalized_database_translations(translations)
    manual = json.loads((ROOT / 'tools' / 'goes_macro_translations.json').read_text(encoding='utf-8'))
    fixed = 0
    failures = []
    for record in extract_display_strings():
        if int(record['type']) not in (1, 13, 14):
            continue
        raw = str(record['source'])
        key = database_key(raw)
        target = translations.get(key)
        if target is None:
            normalized = normalize_key(key)
            if normalized not in ambiguous_keys:
                target = normalized_translations.get(normalized)
        if target is None:
            target = manual.get(raw)
        if target is None or not MACROS.search(raw):
            continue
        try:
            repaired = restore_name_macros(raw, str(target))
            if repaired != target:
                fixed += 1
        except ValueError as error:
            failures.append({'source': raw, 'translation': target, 'error': str(error)})
    print('repairable_macro_records:', fixed, 'unresolved_macro_records:', len(failures))
    for failure in failures[:60]:
        print(repr(failure))
    (WORK / 'goes_macro_audit.json').write_text(json.dumps({'repairable_records': fixed, 'unresolved': failures}, ensure_ascii=False, indent=2), encoding='utf-8')

def inspect_archive() -> None:
    archive_path = GAME / 'cmp.psarc'
    parsed = parse_psarc(archive_path.read_bytes())
    unpacked = WORK / 'x' / 'cmp'
    mismatches = []
    for member in parsed['members']:
        path = unpacked.joinpath(*member.name.split('/'))
        if not path.exists() or path.read_bytes() != member.data:
            mismatches.append(member.name)
    print(f'archive={archive_path} size={archive_path.stat().st_size} sha256={sha256(archive_path)}')
    print('header:', parsed['version'], parsed['compression'], 'toc', parsed['toc_size'], 'entries', len(parsed['entries']), 'blocks', len(parsed['block_values']))
    print('members:', len(parsed['members']), 'decompressed_member_mismatches:', mismatches[:20])
    print('path_md5_valid:', parsed['path_md5_valid'], 'empty_blocks:', parsed['empty_block_count'])

@dataclass
class PsarcMember:
    name: str
    digest: bytes
    data: bytes
    compressed_blocks: list[bytes]
    block_values: list[int]

def parse_psarc(raw: bytes) -> dict[str, object]:
    if raw[:4] != b'PSAR' or len(raw) < 32:
        raise ValueError('not a PSARC file')
    version = struct.unpack_from('>I', raw, 4)[0]
    compression = raw[8:12]
    toc_size, entry_size, entry_count, block_size, flags = struct.unpack_from('>IIIII', raw, 12)
    if version != 65540 or entry_size != 30 or block_size == 0:
        raise ValueError(f'unexpected PSARC header: {version:#x}, {entry_size}, {block_size}')
    if toc_size > len(raw) or toc_size < 32 + entry_size * entry_count:
        raise ValueError('invalid PSARC table bounds')
    entries = []
    position = 32
    for _ in range(entry_count):
        item = raw[position:position + entry_size]
        if len(item) != entry_size:
            raise ValueError('truncated PSARC entry')
        entries.append({'digest': item[:16], 'first_block': int.from_bytes(item[16:20], 'big'), 'size': int.from_bytes(item[20:25], 'big'), 'offset': int.from_bytes(item[25:30], 'big')})
        position += entry_size
    block_table_offset = position
    table_bytes = toc_size - block_table_offset
    if table_bytes % 2:
        raise ValueError('invalid PSARC block table length')
    block_count = table_bytes // 2
    block_values = list(struct.unpack_from(f'>{block_count}H', raw, block_table_offset)) if block_count else []
    compressed_blocks = []
    data_position = toc_size
    for value in block_values:
        stored_size = 0 if value == 0 else value
        block = raw[data_position:data_position + stored_size]
        if len(block) != stored_size:
            raise ValueError('truncated PSARC block data')
        compressed_blocks.append(block)
        data_position += stored_size
    if data_position != len(raw):
        raise ValueError(f'unexpected PSARC trailer: {len(raw) - data_position} bytes')

    def uncompress_member(entry: dict[str, object], keep_blocks: bool=False):
        size = int(entry['size'])
        first_block = int(entry['first_block'])
        count = max(1, (size + block_size - 1) // block_size)
        if first_block < 0 or first_block + count > len(compressed_blocks):
            raise ValueError('PSARC entry references invalid blocks')
        output = bytearray()
        selected = compressed_blocks[first_block:first_block + count]
        selected_values = block_values[first_block:first_block + count]
        for raw_block, block_value in zip(selected, selected_values):
            if block_value == 0:
                decoded = b''
            elif raw_block[:2] == b'x\x9c' or raw_block[:2] == b'x\xda' or raw_block[:2] == b'x\x01':
                decoded = zlib.decompress(raw_block)
            else:
                decoded = raw_block
            output.extend(decoded)
        data = bytes(output[:size])
        if len(data) != size:
            raise ValueError(f'PSARC member size mismatch: expected {size}, got {len(data)}')
        return (data, selected, selected_values) if keep_blocks else data
    path_table, path_blocks, path_values = uncompress_member(entries[0], keep_blocks=True)
    decoded_names = path_table.decode('utf-8', 'strict').replace('\r', '')
    names_candidates = [[name for name in decoded_names.split('\n') if name], [name for name in decoded_names.replace('\x00', '\n').split('\n') if name], [name for name in decoded_names.replace('\n', '\x00').split('\x00') if name]]
    names = next((items for items in names_candidates if len(items) == entry_count - 1), None)
    if names is None:
        raise ValueError(f'PSARC name count mismatch: expected {entry_count - 1}')
    members = []
    path_md5_valid = True
    empty_block_count = 0
    for name, entry in zip(names, entries[1:]):
        normalized_name = name.replace('\\', '/')
        if normalized_name.startswith('/') or '..' in normalized_name.split('/'):
            raise ValueError(f'unsafe PSARC member path: {normalized_name}')
        expected_digest = hashlib.md5(normalized_name.encode('utf-8')).digest()
        path_md5_valid = path_md5_valid and expected_digest == entry['digest']
        data, member_blocks, member_values = uncompress_member(entry, keep_blocks=True)
        empty_block_count += sum((value == 0 for value in member_values))
        members.append(PsarcMember(normalized_name, entry['digest'], data, member_blocks, member_values))
    if len({member.name for member in members}) != len(members):
        raise ValueError('duplicate PSARC member names')
    return {'version': version, 'compression': compression.decode('ascii', 'replace'), 'toc_size': toc_size, 'entry_size': entry_size, 'entries': entries, 'flags': flags, 'block_size': block_size, 'block_values': block_values, 'path_md5_valid': path_md5_valid, 'empty_block_count': empty_block_count, 'members': members, 'path_table': path_table, 'path_blocks': path_blocks, 'path_values': path_values}

def pack_psarc(raw: bytes, replacements: dict[str, bytes]) -> bytes:
    parsed = parse_psarc(raw)
    entries = parsed['entries']
    block_size = parsed['block_size']
    members = parsed['members']
    if len(replacements.keys() - {member.name for member in members}) > 0:
        missing = replacements.keys() - {member.name for member in members}
        raise ValueError(f'cannot add PSARC members in this build: {sorted(missing)}')
    member_blocks: list[list[bytes]] = []
    member_sizes: list[list[int]] = []
    member_payloads: list[bytes] = []
    for member in members:
        new_data = replacements.get(member.name, member.data)
        member_payloads.append(new_data)
        if new_data == member.data:
            member_blocks.append(member.compressed_blocks)
            member_sizes.append(member.block_values)
            continue
        blocks = [new_data[index:index + block_size] for index in range(0, len(new_data), block_size)]
        if not blocks:
            blocks = [b'']
        encoded_blocks = [zlib.compress(block, 9) if block else b'' for block in blocks]
        if any((len(block) > 65535 for block in encoded_blocks)):
            raise ValueError(f'compressed PSARC block exceeds 16-bit table limit: {member.name}')
        member_blocks.append(encoded_blocks)
        member_sizes.append([len(block) for block in encoded_blocks])
    all_blocks = [parsed['path_blocks'], *member_blocks]
    all_sizes = [parsed['path_values'], *member_sizes]
    flat_blocks = [block for file_blocks in all_blocks for block in file_blocks]
    flat_sizes = [size for file_sizes in all_sizes for size in file_sizes]
    toc_size = 32 + len(entries) * 30 + len(flat_sizes) * 2
    new_entries = []
    data_position = toc_size
    new_entries.append(entries[0]['digest'] + 0 .to_bytes(4, 'big') + len(parsed['path_table']).to_bytes(5, 'big') + data_position.to_bytes(5, 'big'))
    data_position += sum((len(block) for block in parsed['path_blocks']))
    first_block = len(parsed['path_blocks'])
    for member, entry, file_data, file_blocks, file_sizes in zip(members, entries[1:], member_payloads, member_blocks, member_sizes):
        if len(file_data) >= 1 << 40 or data_position >= 1 << 40:
            raise ValueError('PSARC member exceeds 40-bit size or offset')
        packed_entry = member.digest + first_block.to_bytes(4, 'big') + len(file_data).to_bytes(5, 'big') + data_position.to_bytes(5, 'big')
        new_entries.append(packed_entry)
        first_block += len(file_blocks)
        data_position += sum((len(block) for block in file_blocks))
    table = struct.pack(f'>{len(flat_sizes)}H', *flat_sizes) if flat_sizes else b''
    header = raw[:12] + struct.pack('>IIIII', toc_size, 30, len(entries), block_size, parsed['flags'])
    return header + b''.join(new_entries) + table + b''.join(flat_blocks)

def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == 'db':
        inspect_database()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'missing':
        inspect_missing()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'ui':
        inspect_ui()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'macros':
        inspect_macrofix()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'names':
        inspect_nameplates()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'ctitle':
        inspect_ctitle()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'ctitle_audit':
        inspect_ctitle_audit()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'translation_audit':
        audit_display_translations()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'repack_audit':
        audit_psarc_repacker()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'font_audit':
        audit_fonts()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'update_audit':
        audit_update_package()
        return
    if len(sys.argv) > 1 and sys.argv[1] == 'build':
        build_patch()
        return
    inspect_archive()
    inspect_database()
if __name__ == '__main__':
    main()
