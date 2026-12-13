from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict, dataclass
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import unicodedata
import zipfile
import UnityPy
WORK_ROOT = Path(__file__).resolve().parents[1]
EXTRACTION_ROOT = WORK_ROOT / 'reports' / 'extraction_reaudit'
EXTRACTION_INPUT = EXTRACTION_ROOT / 'extract_input'
SCRIPT_BUNDLE_ROOT = WORK_ROOT / 'source_unpack' / 'verified_scripts'
NAMEPLATE_PATH = WORK_ROOT / 'reports' / 'nameplate_zh.json'
TRANSLATION_ARCHIVE = Path(_ptp_config.value('input_168e731998'))
GIVEN_NAME_MACRO = '{GivenName}'
NAMEPLATE_OPENERS = ('「', '『', '（', '(')
EXCLUDED_NATIVE_TABLE_PC = 30422020
EV00_NATIVE_TABLE_PC = 35902984
EV03_NATIVE_TABLE_PCS = {'EV03_01': 29199080, 'EV03_02': 29543108, 'EV03_03': 29886932}
STYLE_TAG_PATTERN = re.compile('</?style(?:\\s*=\\s*(?:\\"[^\\"]*\\"|\'[^\']*\'|[^\\s>]+))?\\s*>', re.IGNORECASE)
INLINE_STYLE_ANCHORS = {('EV22_01', 6449, 'CMsg', 'EV22_0438'): '太可惜了」'}

@dataclass
class ScriptContainer:
    path: Path
    environment: object
    bundle_file: object
    mono_object: object
    tree: dict
    references: dict
    lines: dict
    original_payloads: dict

@dataclass
class PlannedChange:
    script: str
    line: int
    kind: str
    key: str
    actor: str
    source_literal_id: int
    source_literal: str
    translation_source: str
    translation_target: str
    translation_origin: str
    field_path: str
    command_rid: int
    parameter_index: int | None
    original_field_value: str
    replacement_field_value: str
    macro_origin: str
    style_origin: str
    speaker_split: str
    bundle_name: str
    bundle_sha256: str

def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def normalize_translation_key(value: str) -> str:
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', value))

def normalize_default_name_variant_key(value: str) -> str:
    normalized = normalize_translation_key(value)
    aliases = sorted((GIVEN_NAME_MACRO, 'ヨルカ', 'Yolca'), key=len, reverse=True)
    for alias in aliases:
        normalized_alias = normalize_translation_key(alias)
        normalized = normalized.replace(normalized_alias, '{PLAYER_GIVEN}')
    return normalized

def read_metadata_strings(path: Path) -> list[str]:
    metadata = path.read_bytes()
    header = struct.unpack_from('<11I', metadata)
    if header[0] != 4205910959 or header[1] != 39:
        raise ValueError('Unexpected IL2CPP metadata signature or version.')
    table_offset, table_size, literal_count, data_offset, data_size, entry_count = header[2:8]
    if table_size != literal_count * 4 or literal_count != entry_count + 1:
        raise ValueError('Unexpected IL2CPP string-literal table layout.')
    if data_offset + data_size > len(metadata):
        raise ValueError('IL2CPP string-literal data exceeds metadata bounds.')
    offsets = struct.unpack_from(f'<{literal_count}I', metadata, table_offset)
    if offsets[0] != 0 or offsets[-1] != data_size:
        raise ValueError('IL2CPP string-literal offsets do not match the data heap.')
    if any((left > right for left, right in zip(offsets, offsets[1:]))):
        raise ValueError('IL2CPP string-literal offsets are not monotonic.')
    return [metadata[data_offset + start:data_offset + end].decode('utf-8') for start, end in zip(offsets, offsets[1:])]

def read_translations(path: Path) -> tuple[dict[str, str], dict[str, str], dict[str, str], int]:
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if name.endswith('.sqlite')]
        if len(members) != 1:
            raise ValueError(f'Expected one SQLite database, found {len(members)}.')
        database = sqlite3.connect(':memory:')
        database.deserialize(archive.read(members[0]))
    exact_candidates: dict[str, set[str]] = defaultdict(set)
    normalized_candidates: dict[str, set[str]] = defaultdict(set)
    default_name_candidates: dict[str, set[str]] = defaultdict(set)
    for source, raw_translation in database.execute('select source,machineTrans from artificialtrans'):
        try:
            decoded = json.loads(raw_translation or '{}', strict=False)
        except (TypeError, json.JSONDecodeError):
            continue
        target = decoded.get('rengong')
        if isinstance(source, str) and isinstance(target, str) and target:
            exact_candidates[source].add(target)
            normalized_candidates[normalize_translation_key(source)].add(target)
            default_name_key = normalize_default_name_variant_key(source)
            if default_name_key != normalize_translation_key(source):
                default_name_candidates[default_name_key].add(target)
    database.close()
    exact_conflicts = {key: sorted(values) for key, values in exact_candidates.items() if len(values) > 1}
    normalized_conflicts = {key: sorted(values) for key, values in normalized_candidates.items() if len(values) > 1}
    if exact_conflicts or normalized_conflicts:
        raise ValueError(f'Translation lookup conflicts: exact={len(exact_conflicts)}, normalized={len(normalized_conflicts)}.')
    exact = {key: next(iter(values)) for key, values in exact_candidates.items()}
    normalized = {key: next(iter(values)) for key, values in normalized_candidates.items()}
    default_name_conflicts = {key: sorted(values) for key, values in default_name_candidates.items() if len(values) > 1}
    default_name_variants = {key: next(iter(values)) for key, values in default_name_candidates.items() if len(values) == 1}
    return (exact, normalized, default_name_variants, len(default_name_conflicts))

def lookup_translation(source: str, exact: dict[str, str], normalized: dict[str, str], default_name_variants: dict[str, str] | None=None) -> tuple[str | None, str]:
    if source in exact:
        return (exact[source], 'sqlite_exact')
    target = normalized.get(normalize_translation_key(source))
    if target is not None:
        return (target, 'sqlite_nfkc_whitespace')
    if default_name_variants is not None:
        target = default_name_variants.get(normalize_default_name_variant_key(source))
        if target is not None:
            return (target, 'sqlite_default_name_variant')
    return (None, 'missing')

def read_native_table_maps(arrays_path: Path, strings: list[str], scripts: set[str], duplicate_keys: dict[str, list[str]]) -> dict[str, dict[str, int]]:
    arrays = json.loads(arrays_path.read_text('utf-8'))
    chapter_tables: dict[str, list[tuple[int, dict[str, int]]]] = defaultdict(list)
    for array_record in arrays:
        pc = array_record['pc']
        size = array_record['size']
        values = {int(index): value for index, value in array_record['values'].items()}
        text_values = array_record['text_values']
        if pc == EXCLUDED_NATIVE_TABLE_PC or size % 3 or len(values) != size:
            continue
        triples = []
        for offset in range(0, size, 3):
            key = text_values.get(str(offset))
            literal_id = values[offset + 1]
            if not isinstance(key, str):
                raise ValueError(f'Missing native key text at {hex(pc)} slot {offset}.')
            if literal_id < 0 or literal_id >= len(strings):
                raise ValueError(f'Native literal ID outside metadata table: {literal_id}.')
            triples.append((key, literal_id))
        identifier_count = sum((bool(re.fullmatch('[A-Za-z0-9_]+', key)) for key, _ in triples))
        if not triples or identifier_count < len(triples) * 0.9:
            continue
        chapter = next((match.group(1) for key, _ in triples if (match := re.match('(EV\\d+)_', key))), None)
        if chapter:
            mapping: dict[str, int] = {}
            for key, literal_id in triples:
                if key in mapping and mapping[key] != literal_id:
                    duplicate_keys.setdefault(hex(pc), []).append(key)
                mapping[key] = literal_id
            chapter_tables[chapter].append((pc, mapping))
    result: dict[str, dict[str, int]] = {}
    for script in scripts:
        chapter = script.rsplit('_', 1)[0]
        selected_tables = chapter_tables.get(chapter, [])
        if script == 'EV00_01':
            selected_tables = [(pc, mapping) for tables in chapter_tables.values() for pc, mapping in tables if pc == EV00_NATIVE_TABLE_PC]
        if script.startswith('EV01_') and selected_tables:
            first_pc = min((pc for pc, _ in selected_tables))
            selected_tables = [(pc, mapping) for pc, mapping in selected_tables if pc == first_pc]
        if script.startswith('EV03_') and len(selected_tables) > 1:
            selected_pc = EV03_NATIVE_TABLE_PCS.get(script)
            selected_tables = [(pc, mapping) for pc, mapping in selected_tables if pc == selected_pc]
        merged: dict[str, int] = {}
        for pc, mapping in selected_tables:
            for key, literal_id in mapping.items():
                if key in merged and merged[key] != literal_id:
                    raise ValueError(f'Selected native tables conflict for {script}:{key}.')
                merged[key] = literal_id
        result[script] = merged
    return result

def load_script_containers(path: Path) -> dict[str, ScriptContainer]:
    containers: dict[str, ScriptContainer] = {}
    for bundle_path in sorted(path.glob('*.bundle')):
        source_bytes = bundle_path.read_bytes()
        environment = UnityPy.load(source_bytes)
        mono_objects = [obj for obj in environment.objects if obj.type.name == 'MonoBehaviour']
        if len(mono_objects) != 1:
            raise ValueError(f'{bundle_path.name} has {len(mono_objects)} MonoBehaviour objects.')
        mono_object = mono_objects[0]
        tree = mono_object.read_typetree()
        script = tree.get('m_Name')
        if not isinstance(script, str) or not script:
            raise ValueError(f'Missing script name in {bundle_path.name}.')
        references = {entry['rid']: entry for entry in tree['references']['RefIds']}
        lines: dict[int, list[dict]] = defaultdict(list)
        for entry in references.values():
            line_index = entry.get('data', {}).get('lineIndex')
            if line_index is not None:
                lines[line_index].append(entry)
        if script in containers:
            raise ValueError(f'Duplicate script bundle for {script}.')
        containers[script] = ScriptContainer(path=bundle_path, environment=environment, bundle_file=next(iter(environment.files.values())), mono_object=mono_object, tree=tree, references=references, lines=dict(lines), original_payloads={(obj.path_id, obj.type.name): obj.get_raw_data() for obj in environment.objects})
    return containers

def first_opening_position(value: str) -> int | None:
    positions = [value.find(opener) for opener in NAMEPLATE_OPENERS]
    visible_positions = [position for position in positions if position > 0]
    return min(visible_positions) if visible_positions else None

def collect_speaker_prefixes(rows: list[dict], exact: dict[str, str], normalized: dict[str, str], default_name_variants: dict[str, str]) -> dict[str, set[str]]:
    prefixes: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        speaker = row.get('name') or ''
        if not speaker:
            continue
        source = row.get('rendered') or row.get('text') or ''
        target, _ = lookup_translation(source, exact, normalized, default_name_variants)
        if target is None:
            continue
        position = first_opening_position(target)
        if position is not None:
            prefix = target[:position].strip()
            if prefix:
                prefixes[speaker].add(prefix)
    return prefixes

def split_speaker_from_target(row: dict, source_literal: str, target: str, exact: dict[str, str], normalized: dict[str, str], default_name_variants: dict[str, str], nameplates: dict[str, str], normalized_nameplates: dict[str, str], speaker_prefixes: dict[str, set[str]]) -> tuple[str, str]:
    speaker = row.get('name') or ''
    if speaker:
        candidates = set(speaker_prefixes.get(speaker, set()))
        direct_name, _ = lookup_translation(speaker, exact, normalized, default_name_variants)
        if direct_name:
            candidates.add(direct_name)
        nameplate = nameplates.get(speaker)
        if nameplate is None:
            nameplate = normalized_nameplates.get(normalize_default_name_variant_key(speaker))
        if nameplate:
            candidates.add(nameplate)
        for candidate in sorted(candidates, key=len, reverse=True):
            if candidate and target.startswith(candidate):
                return (target[len(candidate):], 'speaker_prefix')
        if target.startswith(NAMEPLATE_OPENERS):
            return (target, 'body_only')
        position = first_opening_position(target)
        if position is not None:
            prefix = target[:position].strip()
            if prefix in candidates:
                return (target[position:], 'quoted_speaker_prefix')
            raise ValueError(f"Unverified speaker prefix at {row['script']}:{row['line']}: {prefix!r}")
        return (target, 'body_only_no_prefix')
    if source_literal.startswith(NAMEPLATE_OPENERS):
        position = first_opening_position(target)
        if position is not None:
            prefix = target[:position].strip()
            known_prefixes = {prefix_value for values in speaker_prefixes.values() for prefix_value in values}
            if prefix in known_prefixes:
                return (target[position:], 'unattributed_speaker_prefix')
            return (target, 'body_quote_prefix_retained')
    return (target, 'none')

def restore_given_name_macro(selector: tuple[str, int, str, str], source_literal: str, body: str, given_name_translation: str | None) -> tuple[str, str]:
    macro_count = source_literal.count(GIVEN_NAME_MACRO)
    if not macro_count:
        return (body, 'none')
    if not given_name_translation:
        raise ValueError('The default given-name translation is unavailable.')
    occurrences = body.count(given_name_translation)
    if occurrences == macro_count:
        return (body.replace(given_name_translation, GIVEN_NAME_MACRO), 'restored')
    raise ValueError(f'Ambiguous GivenName occurrence count at {selector}: source={macro_count}, target={occurrences}.')

def restore_style_tags(selector: tuple[str, int, str, str], source_literal: str, target: str) -> tuple[str, str]:
    tags = list(STYLE_TAG_PATTERN.finditer(source_literal))
    if not tags:
        return (target, 'none')
    if len(tags) != 2:
        raise ValueError(f'Unexpected style-tag structure at {selector}.')
    opening = tags[0].group(0)
    closing = tags[1].group(0)
    if not opening.lower().startswith('<style') or closing.lower() != '</style>':
        raise ValueError(f'Unexpected style-tag order at {selector}.')
    if source_literal.startswith(opening) and source_literal.endswith(closing):
        return (opening + target + closing, 'whole_translation')
    anchor = INLINE_STYLE_ANCHORS.get(selector)
    if anchor and target.count(anchor) == 1 and target.endswith(anchor):
        anchor_position = target.rfind(anchor)
        styled_target = target[:anchor_position] + opening + target[anchor_position:] + closing
        return (styled_target, 'inline_translation_anchor')
    raise ValueError(f'Style-tag span cannot be mapped at {selector}.')

def command_for_row(tree: dict, references: dict[int, dict], row: dict, lines: dict[int, list[dict]] | None=None) -> tuple[dict, int]:
    if lines is None:
        line_map: dict[int, list[dict]] = defaultdict(list)
        for entry in tree['references']['RefIds']:
            line_index = entry.get('data', {}).get('lineIndex')
            if line_index is not None:
                line_map[line_index].append(entry)
        lines = dict(line_map)
    script_lines = [entry for entry in lines.get(row['line'], []) if entry['type']['class'] == 'CommandScriptLine']
    if len(script_lines) != 1:
        raise ValueError(f"Expected one command line at {row['script']}:{row['line']}, found {len(script_lines)}.")
    command_rid = script_lines[0]['data']['command']['rid']
    command = references[command_rid]
    if command['type']['class'] != row['kind']:
        raise ValueError(f"Command type mismatch at {row['script']}:{row['line']}: {command['type']['class']} != {row['kind']}.")
    return (command, command_rid)

def build_plan() -> tuple[list[PlannedChange], dict]:
    rows_path = EXTRACTION_INPUT / 'extraction_rows.json'
    arrays_path = EXTRACTION_INPUT / 'native_string_arrays.json'
    metadata_path = EXTRACTION_ROOT / 'global-metadata.dat'
    rows = json.loads(rows_path.read_text('utf-8'))
    strings = read_metadata_strings(metadata_path)
    exact, normalized, default_name_variants, default_name_conflict_count = read_translations(TRANSLATION_ARCHIVE)
    nameplate_data = json.loads(NAMEPLATE_PATH.read_text('utf-8'))
    nameplates = nameplate_data['translations']
    nameplate_candidates: dict[str, set[str]] = defaultdict(set)
    for source, target in nameplates.items():
        nameplate_candidates[normalize_default_name_variant_key(source)].add(target)
    normalized_nameplates = {key: next(iter(values)) for key, values in nameplate_candidates.items() if len(values) == 1}
    ambiguous_nameplate_keys = sum((len(values) > 1 for values in nameplate_candidates.values()))
    exefs_report = json.loads((EXTRACTION_ROOT / 'exefs_reaudit.json').read_text('utf-8'))
    main_path = EXTRACTION_ROOT / 'main'
    if sha256_file(main_path) != exefs_report['main_sha256']:
        raise ValueError('The audited main executable hash does not match the report.')
    script_names = {row['script'] for row in rows}
    native_table_duplicate_keys: dict[str, list[str]] = {}
    table_maps = read_native_table_maps(arrays_path, strings, script_names, native_table_duplicate_keys)
    containers = load_script_containers(SCRIPT_BUNDLE_ROOT)
    missing_bundles = sorted(script_names - set(containers))
    if missing_bundles:
        raise ValueError(f'Missing script bundles: {missing_bundles}.')
    bundle_hashes = {script: sha256_file(container.path) for script, container in containers.items()}
    speaker_prefixes = collect_speaker_prefixes(rows, exact, normalized, default_name_variants)
    given_name_translation, _ = lookup_translation('ヨルカ', exact, normalized, default_name_variants)
    if not given_name_translation:
        raise ValueError('The Japanese default name has no database translation.')
    plan: list[PlannedChange] = []
    skipped = []
    translation_origins = Counter()
    macro_origins = Counter()
    style_origins = Counter()
    split_origins = Counter()
    literal_targets: dict[int, set[str]] = defaultdict(set)
    kind_counts = Counter()
    selector_keys = set()
    comma_suffix_counts = Counter()
    for row in rows:
        selector = (row['script'], row['line'], row['kind'], row['key'])
        if selector in selector_keys:
            raise ValueError(f'Duplicate extraction selector: {selector}.')
        selector_keys.add(selector)
        literal_id = table_maps[row['script']].get(row['key'])
        if literal_id is None:
            skipped.append({'selector': selector, 'reason': 'native_table_key_missing', 'actor': row.get('actor', ''), 'text': row.get('text', '')})
            continue
        source_literal = strings[literal_id]
        translation_source = row.get('rendered') or row.get('text') or ''
        target, translation_origin = lookup_translation(translation_source, exact, normalized, default_name_variants)
        if target is None:
            raise ValueError(f'Missing translation at {selector}.')
        body, split_origin = split_speaker_from_target(row, source_literal, target, exact, normalized, default_name_variants, nameplates, normalized_nameplates, speaker_prefixes)
        body, macro_origin = restore_given_name_macro(selector, source_literal, body, given_name_translation)
        body, style_origin = restore_style_tags(selector, source_literal, body)
        if '\x00' in body or '\r' in body:
            raise ValueError(f'Invalid control character at {selector}.')
        command, command_rid = command_for_row(containers[row['script']].tree, containers[row['script']].references, row, containers[row['script']].lines)
        if row['kind'] == 'CMsg':
            original_field = command['data']['Text']['value']
            parts = original_field.split(',')
            if len(parts) < 2 or parts[0] != row['actor'] or parts[1] != row['key']:
                raise ValueError(f'CMsg actor/key mismatch at {selector}: {original_field!r}.')
            if ',' in body:
                raise ValueError(f'Translation would alter CMsg separator structure at {selector}.')
            parts[1] = body
            replacement_field = ','.join(parts)
            field_path = 'Text.value[1]'
            parameter_index = None
            comma_suffix_counts[len(parts)] += 1
        else:
            values = command['data']['Param']['value']
            matching_indices = [index for index, value in enumerate(values) if value.get('value') == row['key']]
            if len(matching_indices) != 1:
                raise ValueError(f'Choice parameter mismatch at {selector}: {matching_indices}.')
            parameter_index = matching_indices[0]
            original_field = values[parameter_index]['value']
            replacement_field = body
            field_path = f'Param.value[{parameter_index}].value'
        plan.append(PlannedChange(script=row['script'], line=row['line'], kind=row['kind'], key=row['key'], actor=row.get('actor', ''), source_literal_id=literal_id, source_literal=source_literal, translation_source=translation_source, translation_target=body, translation_origin=translation_origin, field_path=field_path, command_rid=command_rid, parameter_index=parameter_index, original_field_value=original_field, replacement_field_value=replacement_field, macro_origin=macro_origin, style_origin=style_origin, speaker_split=split_origin, bundle_name=containers[row['script']].path.name, bundle_sha256=bundle_hashes[row['script']]))
        translation_origins[translation_origin] += 1
        macro_origins[macro_origin] += 1
        style_origins[style_origin] += 1
        split_origins[split_origin] += 1
        kind_counts[row['kind']] += 1
        literal_targets[literal_id].add(body)
    if len(plan) + len(skipped) != len(rows):
        raise ValueError('Planned and skipped record totals do not equal extraction rows.')
    source_hashes = {'extraction_rows_sha256': sha256_file(rows_path), 'native_string_arrays_sha256': sha256_file(arrays_path), 'global_metadata_sha256': sha256_file(metadata_path), 'translation_archive_sha256': sha256_file(TRANSLATION_ARCHIVE), 'nameplate_ledger_sha256': sha256_file(NAMEPLATE_PATH), 'main_sha256': sha256_file(main_path)}
    for script, container in sorted(containers.items()):
        source_hashes[f'bundle:{script}'] = bundle_hashes[script]
    shared_literal_conflicts = {literal_id: sorted(targets) for literal_id, targets in literal_targets.items() if len(targets) > 1}
    report = {'runtime_tested': False, 'files_written': False, 'record_total': len(rows), 'planned_changes': len(plan), 'skipped_records': skipped, 'counts_by_kind': dict(kind_counts), 'translation_provenance': dict(translation_origins), 'translation_lookup': {'exact_entry_count': len(exact), 'nfkc_whitespace_entry_count': len(normalized), 'default_name_variant_entry_count': len(default_name_variants), 'default_name_variant_conflict_count': default_name_conflict_count, 'ambiguous_nameplate_key_count': ambiguous_nameplate_keys, 'policy': 'exact, then NFKC/whitespace normalization, then unique protagonist given-name alias matching'}, 'macro_provenance': dict(macro_origins), 'style_provenance': dict(style_origins), 'speaker_split_methods': dict(split_origins), 'cmsg_comma_field_counts': dict(comma_suffix_counts), 'shared_native_literal_conflict_ids': len(shared_literal_conflicts), 'shared_native_literal_extra_variants': sum((len(targets) - 1 for targets in shared_literal_conflicts.values())), 'nameplate_conflicts_reviewed': nameplate_data['summary']['conflicting_translation_entries'], 'native_table_duplicate_key_counts': {pc: len(keys) for pc, keys in native_table_duplicate_keys.items()}, 'source_hashes': source_hashes, 'preview': [asdict(entry) for entry in plan[:3]]}
    return (plan, report)

def apply_plan_to_tree(tree: dict, entries: list[PlannedChange]) -> dict:
    expected = deepcopy(tree)
    references = {entry['rid']: entry for entry in expected['references']['RefIds']}
    line_map: dict[int, list[dict]] = defaultdict(list)
    for entry in expected['references']['RefIds']:
        line_index = entry.get('data', {}).get('lineIndex')
        if line_index is not None:
            line_map[line_index].append(entry)
    lines = dict(line_map)
    for planned in entries:
        row = {'script': planned.script, 'line': planned.line, 'kind': planned.kind}
        command, command_rid = command_for_row(expected, references, row, lines)
        if command_rid != planned.command_rid:
            raise ValueError(f'RID changed at {planned.script}:{planned.line}.')
        if planned.kind == 'CMsg':
            original = command['data']['Text']['value']
            if original != planned.original_field_value:
                raise ValueError(f'Source CMsg changed at {planned.script}:{planned.line}.')
            command['data']['Text']['value'] = planned.replacement_field_value
        else:
            values = command['data']['Param']['value']
            index = planned.parameter_index
            if index is None or values[index]['value'] != planned.original_field_value:
                raise ValueError(f'Source choice changed at {planned.script}:{planned.line}.')
            values[index]['value'] = planned.replacement_field_value
    return expected

def collect_object_payloads(environment) -> dict[tuple[int, str], bytes]:
    return {(obj.path_id, obj.type.name): obj.get_raw_data() for obj in environment.objects}

def validate_memory_roundtrip(plan: list[PlannedChange]) -> dict:
    by_script: dict[str, list[PlannedChange]] = defaultdict(list)
    for entry in plan:
        by_script[entry.script].append(entry)
    containers = load_script_containers(SCRIPT_BUNDLE_ROOT)
    rebuilt_count = 0
    changed_object_count = 0
    for script, entries in by_script.items():
        container = containers[script]
        expected_tree = apply_plan_to_tree(container.tree, entries)
        container.mono_object.save_typetree(expected_tree)
        rebuilt = container.bundle_file.save(packer='original')
        reopened = UnityPy.load(rebuilt)
        readback_objects = [obj for obj in reopened.objects if obj.type.name == 'MonoBehaviour']
        if len(readback_objects) != 1:
            raise ValueError(f'Round-trip MonoBehaviour count changed for {script}.')
        if readback_objects[0].read_typetree() != expected_tree:
            raise ValueError(f'Round-trip tree mismatch for {script}.')
        before_payloads = container.original_payloads
        after_payloads = collect_object_payloads(reopened)
        if before_payloads.keys() != after_payloads.keys():
            raise ValueError(f'Round-trip object set changed for {script}.')
        changed_keys = {key for key in before_payloads if before_payloads[key] != after_payloads[key]}
        mono_key = (container.mono_object.path_id, 'MonoBehaviour')
        if changed_keys != {mono_key}:
            raise ValueError(f'Unexpected changed objects for {script}: {sorted(changed_keys)}.')
        rebuilt_count += 1
        changed_object_count += len(changed_keys)
    return {'round_tripped_bundles_in_memory': rebuilt_count, 'changed_object_payloads': changed_object_count, 'files_written': False}

def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--memory-roundtrip', action='store_true', help='Serialize planned changes in memory and verify readback without writing files.')
    args = parser.parse_args()
    plan, report = build_plan()
    if args.memory_roundtrip:
        report['memory_roundtrip'] = validate_memory_roundtrip(plan)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
