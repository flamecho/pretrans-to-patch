from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import argparse
import hashlib
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path
ROOT = Path(_ptp_config.value('input_d310ff3a76'))
SCRIPTS = ROOT / 'scripts'
OUTPUT_DEFAULT = ROOT / 'stage_static_native_560_2026-12-01_v2'
HELPER_PATH = SCRIPTS / 'redirect_static_native_literals.py'
UI_LEDGER_PATH = ROOT / 'reports' / 'ui_array_translation_ledger_2026-11-30.json'
SUPPLEMENT_LEDGER_PATH = ROOT / 'reports' / 'ui_array_translation_ledger_supplement_2026-11-30.json'
EXPECTED_MAIN_SHA256 = '996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477'
EXPECTED_METADATA_SHA256 = 'cd18fb031ca017bbc5764daf1d88f38cc42ff595ea22c7b055b86a487888ece0'
EXPECTED_ARRAYS_SHA256 = 'f3d9248af0d653bd4d1ea26b3c60e0a12099e050a9c35b6a3401f146b2251b36'
EXPECTED_UI_LEDGER_SHA256 = 'dd0ad05b7f5ca09b1a349e2b35b739f9c488766f7a68f57952fcf3c0e60cdf02'
EXPECTED_SUPPLEMENT_LEDGER_SHA256 = '1241948edada33dfc525fd1233ab95795ffe87cda8555a98d1203afa99bf120a'
EXPECTED_NAMEPLATE_LEDGER_SHA256 = '1ce2dd4c171b01ec5597fee7976b5ccf6149bc17b8a454d05295e7f685c40d23'
TOKEN_PATTERN = re.compile('\\{\\{PERSON_[^{}]+\\}\\}|\\{[^{}]+\\}|#s\\d+')
RUNTIME_TOKEN_PREFIX = 2684354561

def import_helper():
    sys.path.insert(0, str(ROOT.parent.parent / 'tools'))
    spec = importlib.util.spec_from_file_location('kaleido_native_redirect_helper', HELPER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Could not load native redirect helper: {HELPER_PATH}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.__dict__
HELPER = import_helper()

def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()

def sha256_path(path: Path) -> str:
    return sha256_bytes(path.read_bytes())

def as_pc(value: int | str) -> int:
    return int(value, 16) if isinstance(value, str) else value

def validate_tokens_and_lines(source: str, target: str, selector: str) -> None:
    if TOKEN_PATTERN.findall(source) != TOKEN_PATTERN.findall(target):
        raise ValueError(f'Formatting token mismatch at {selector}')
    if source.count('\n') != target.count('\n'):
        raise ValueError(f'Newline count mismatch at {selector}')

def append_selector(output: list[dict], arrays_by_pc: dict[int, dict], array_pc: int | str, slot: int, source: str, target: str, kind: str) -> None:
    pc = as_pc(array_pc)
    selector = f'{pc:#x}/{slot}'
    array = arrays_by_pc.get(pc)
    if array is None:
        raise ValueError(f'Unknown native array selector {selector}')
    actual = array['values'].get(str(slot))
    if actual != source:
        raise ValueError(f'Original source mismatch at {selector}: {actual!r} != {source!r}')
    validate_tokens_and_lines(source, target, selector)
    output.append({'array_pc': pc, 'slot': slot, 'source': source, 'target': target, 'kind': kind})

def collect_ui_slots(arrays: list[dict]) -> tuple[list[dict], dict[str, int]]:
    arrays_by_pc = {array['pc']: array for array in arrays}
    ui_ledger = json.loads(UI_LEDGER_PATH.read_text(encoding='utf-8'))
    supplement = json.loads(SUPPLEMENT_LEDGER_PATH.read_text(encoding='utf-8'))
    if sha256_path(UI_LEDGER_PATH) != EXPECTED_UI_LEDGER_SHA256:
        raise ValueError('Existing UI ledger hash differs from the audited input')
    if sha256_path(SUPPLEMENT_LEDGER_PATH) != EXPECTED_SUPPLEMENT_LEDGER_SHA256:
        raise ValueError('Supplement UI ledger hash differs from the audited input')
    if sha256_path(ROOT / 'reports' / 'nameplate_zh.json') != EXPECTED_NAMEPLATE_LEDGER_SHA256:
        raise ValueError('Nameplate ledger hash differs from the audited input')
    if supplement['sources']['existing_ui_ledger_sha256'].lower() != EXPECTED_UI_LEDGER_SHA256:
        raise ValueError('Supplement ledger was not based on the expected UI ledger')
    if supplement['sources']['existing_nameplate_ledger_sha256'].lower() != EXPECTED_NAMEPLATE_LEDGER_SHA256:
        raise ValueError('Supplement ledger was not based on the expected nameplate ledger')
    output = []
    glossary = ui_ledger['glossary']
    for entry in glossary['entries']:
        if len(entry['slots']) != len(entry['source_ja']) or len(entry['slots']) != len(entry['target_zh']):
            raise ValueError('Malformed glossary ledger entry')
        for slot, source, target in zip(entry['slots'], entry['source_ja'], entry['target_zh']):
            append_selector(output, arrays_by_pc, glossary['array_pc'], slot, source, target, 'glossary')
    for entry in ui_ledger['chapter_titles']['entries']:
        for selector in entry['selectors']:
            append_selector(output, arrays_by_pc, selector['array_pc'], selector['slot_index'], entry['source_ja'], entry['target_zh'], 'chapter_title')
    for entry in ui_ledger['chapter_synopses']['entries']:
        append_selector(output, arrays_by_pc, entry['array_pc'], entry['slot_index'], entry['source_ja'], entry['target_zh'], 'chapter_synopsis')
    for entry in ui_ledger['battle_order']['entries']:
        for selector in entry['selectors']:
            append_selector(output, arrays_by_pc, selector['array_pc'], selector['slot_index'], entry['source_ja'], entry['target_zh'], 'battle_order')
    for entry in supplement['voice_settings']['entries']:
        selector = entry['selector']
        append_selector(output, arrays_by_pc, selector['array_pc'], selector['slot_index'], entry['source_ja'], entry['target_zh'], 'voice_setting')
    for entry in supplement['save_load_story_titles']['entries']:
        selector = entry['selector']
        append_selector(output, arrays_by_pc, selector['array_pc'], selector['slot_index'], entry['source_ja'], entry['target_zh'], 'save_load_story_title')
    expected_counts = {'glossary': 66, 'chapter_title': 36, 'chapter_synopsis': 36, 'battle_order': 35, 'voice_setting': 23, 'save_load_story_title': 39}
    actual_counts = {kind: sum((item['kind'] == kind for item in output)) for kind in expected_counts}
    if actual_counts != expected_counts:
        raise ValueError(f'Unexpected UI selector counts: {actual_counts!r}')
    return (output, actual_counts)

def collect_targets(arrays: list[dict], nameplates: dict, nonstory: dict) -> tuple[list[dict], dict[str, int]]:
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import plan_story_field_translations as planner
    exact, normalized, default_name_variants, _default_name_conflicts = planner.read_translations(planner.TRANSLATION_ARCHIVE)
    default_name_target, default_name_origin = planner.lookup_translation('ヨルカ', exact, normalized, default_name_variants)
    if not default_name_target or not default_name_origin.startswith('sqlite_'):
        raise ValueError('The protagonist default name has no database translation.')
    slots = HELPER['target_slots'](arrays, nameplates, nonstory, default_name_target)
    ui_slots, ui_counts = collect_ui_slots(arrays)
    all_slots = slots + ui_slots
    selector_counts = {'dialogue_nameplate': sum((item['kind'] == 'dialogue_nameplate' for item in slots)), 'system_prompt': sum((item['kind'] == 'system_prompt' for item in slots)), 'default_name_initialization': sum((item['kind'] == 'default_name_initialization' for item in slots)), **ui_counts}
    selectors = [(item['array_pc'], item['slot']) for item in all_slots]
    if len(selectors) != len(set(selectors)):
        raise ValueError('Duplicate target selector in merged input ledgers')
    if sum(selector_counts.values()) != len(all_slots) or len(all_slots) != 560:
        raise ValueError(f'Expected 560 unique target selectors, got {len(all_slots)}')
    return (all_slots, selector_counts)

def build_actions(image: bytearray, strings: list[str], patched_strings: list[str], string_ids: dict[str, int], traced_arrays: dict[int, dict], base_memory_loads: dict[int, list[dict]], slots: list[dict]) -> tuple[dict[int, dict], dict[int, set[int]], dict[int, dict]]:
    target_by_load_pc: dict[int, dict] = {}
    selected_base_definitions: dict[int, dict] = {}
    for item in slots:
        traces = traced_arrays.get(item['array_pc'], {}).get('stores', {}).get(item['slot'], [])
        if not traces:
            raise ValueError(f'No original assembly literal-store trace: {item!r}')
        source_ids = {trace['literal_id'] for trace in traces}
        if len(source_ids) != 1:
            raise ValueError(f'Multiple source literal IDs at selector: {item!r}')
        source_id = next(iter(source_ids))
        if strings[source_id] != item['source']:
            raise ValueError(f"Original assembly literal mismatch at selector {item['array_pc']:#x}/{item['slot']}")
        item['source_id'] = source_id
        item['source_literal_addresses'] = sorted({trace['literal_address'] for trace in traces})
        item['source_load_pcs'] = sorted({trace['literal_load_pc'] for trace in traces})
        for trace in traces:
            load_pc = trace['literal_load_pc']
            previous = target_by_load_pc.get(load_pc)
            if previous and (previous['source'] != item['source'] or previous['target'] != item['target']):
                raise ValueError(f'One original load instruction has conflicting targets: {load_pc:#x}')
            target_by_load_pc[load_pc] = item
            definition = trace['literal_base_definition']
            if not definition or definition.get('kind') != 'load':
                raise ValueError(f'Unsupported native literal base: {trace!r}')
            base_pc = definition['pc']
            previous_definition = selected_base_definitions.get(base_pc)
            if previous_definition and previous_definition != definition:
                raise ValueError(f'Base-definition conflict at {base_pc:#x}')
            selected_base_definitions[base_pc] = definition
    actions: dict[int, dict] = {}
    groups: dict[int, set[int]] = {}
    for base_pc in selected_base_definitions:
        group_tokens = set()
        for load in base_memory_loads.get(base_pc, []):
            load_pc = load['load_pc']
            item = target_by_load_pc.get(load_pc)
            if item:
                token_id = string_ids[item['target']]
                token = RUNTIME_TOKEN_PREFIX | token_id << 1
                if token > 4294967295:
                    raise ValueError(f'New metadata token exceeds 32 bits: {item!r}')
                if HELPER['decode_text_token'](token, len(patched_strings)) != token_id:
                    raise ValueError(f'New metadata token failed encoding: {item!r}')
                target_text = item['target']
                is_target = True
            else:
                token = load['raw_value']
                token_id = HELPER['decode_text_token'](token, len(strings))
                target_text = strings[token_id] if token_id is not None else None
                is_target = False
            action = {**load, 'base_definition_pc': base_pc, 'token_value': token, 'token_id': token_id, 'target_text': target_text, 'is_translated_target': is_target}
            previous_action = actions.get(load_pc)
            if previous_action and previous_action != action:
                raise ValueError(f'One load instruction belongs to conflicting base groups: {load_pc:#x}')
            actions[load_pc] = action
            group_tokens.add(token)
        if not group_tokens:
            raise ValueError(f'Selected base group has no traced qword consumers: {base_pc:#x}')
        groups[base_pc] = group_tokens
    missing_loads = set(target_by_load_pc) - set(actions)
    if missing_loads:
        raise ValueError(f'Target load PCs missing from base groups: {sorted(missing_loads)!r}')
    return (actions, groups, target_by_load_pc)

def allocate_groups(groups: dict[int, set[int]], pool_start: int, pool_end: int) -> tuple[dict[int, int], dict[int, set[int]], list[dict]]:
    first_page = pool_start & ~4095
    second_page = pool_end - 1 & ~4095
    pages = [{'page': first_page, 'pool_start': pool_start, 'capacity': (first_page + 4096 - pool_start) // 8}, {'page': second_page, 'pool_start': second_page, 'capacity': (pool_end - second_page) // 8}]
    if first_page == second_page:
        raise ValueError('Expected two distinct literal-pool pages')
    group_sizes = {base_pc: len(tokens) for base_pc, tokens in groups.items()}
    total = sum(group_sizes.values())
    minimum_second_page = max(0, total - pages[0]['capacity'])
    if total > sum((page['capacity'] for page in pages)):
        raise ValueError(f'Conservative base-group token demand {total} exceeds total pool capacity')
    if any((size > pages[0]['capacity'] for size in group_sizes.values())):
        raise ValueError('A base group exceeds the first page capacity')
    states: dict[int, tuple[int, ...]] = {0: ()}
    for base_pc, size in sorted(group_sizes.items(), key=lambda item: (-item[1], item[0])):
        additions = {}
        for used, chosen in sorted(states.items(), reverse=True):
            next_used = used + size
            if next_used <= pages[1]['capacity'] and next_used not in states:
                additions[next_used] = chosen + (base_pc,)
        states.update(additions)
    feasible = [used for used in states if minimum_second_page <= used <= pages[1]['capacity'] and total - used <= pages[0]['capacity']]
    if not feasible:
        raise ValueError('Could not assign whole base groups to the two literal-pool pages')
    second_used = max(feasible)
    second_groups = set(states[second_used])
    page_by_base = {base_pc: second_page if base_pc in second_groups else first_page for base_pc in groups}
    page_tokens = {page['page']: set() for page in pages}
    for base_pc, tokens in groups.items():
        page_tokens[page_by_base[base_pc]].update(tokens)
    for page in pages:
        used = len(page_tokens[page['page']])
        if used > page['capacity']:
            raise ValueError(f"Page {page['page']:#x} needs {used} qwords but has {page['capacity']}")
        page['conservative_group_qwords'] = sum((group_sizes[base_pc] for base_pc, assigned_page in page_by_base.items() if assigned_page == page['page']))
        page['deduplicated_qwords'] = used
        page['assigned_base_groups'] = sum((assigned_page == page['page'] for assigned_page in page_by_base.values()))
    return (page_by_base, page_tokens, pages)

def verify_arrays(arrays: list[dict], readback_arrays: dict[int, dict], strings: list[str], slots: list[dict]) -> int:
    expected = {array['pc']: dict(array['values']) for array in arrays}
    for item in slots:
        expected[item['array_pc']][str(item['slot'])] = item['target']
    checked_strings = 0
    for array_pc, expected_values in expected.items():
        actual_array = readback_arrays.get(array_pc)
        if actual_array is None:
            raise ValueError(f'Native array missing after readback: {array_pc:#x}')
        actual_values = {}
        for slot, traces in actual_array.get('stores', {}).items():
            literal_ids = {trace['literal_id'] for trace in traces}
            if len(literal_ids) != 1:
                raise ValueError(f'Conflicting literal IDs after readback: {array_pc:#x}/{slot}')
            actual_values[str(slot)] = strings[next(iter(literal_ids))]
        if actual_values != expected_values:
            raise ValueError(f'Native array readback mismatch at {array_pc:#x}: expected {len(expected_values)}, got {len(actual_values)}')
        checked_strings += len(expected_values)
    return checked_strings

def build(output_root: Path, extra_slots: list[dict] | None=None) -> dict:
    if output_root.exists():
        raise FileExistsError(f'Refusing to overwrite existing output: {output_root}')
    metadata, strings, arrays, nameplates, nonstory = HELPER['load_inputs']()
    nso = HELPER['MAIN_SOURCE'].read_bytes()
    arrays_bytes = HELPER['ARRAYS_PATH'].read_bytes()
    metadata_sha256 = sha256_bytes(metadata)
    main_sha256 = sha256_bytes(nso)
    arrays_sha256 = sha256_bytes(arrays_bytes)
    if main_sha256 != EXPECTED_MAIN_SHA256:
        raise ValueError(f'Unexpected original NSO input: {main_sha256}')
    if metadata_sha256 != EXPECTED_METADATA_SHA256:
        raise ValueError(f'Unexpected original metadata input: {metadata_sha256}')
    if arrays_sha256 != EXPECTED_ARRAYS_SHA256:
        raise ValueError(f'Unexpected native array inventory input: {arrays_sha256}')
    if nso[64:80].hex().lower() != 'aef1fb44a4223fba3cc364199ce3aa67':
        raise ValueError('Unexpected original NSO Build ID')
    image, traced_arrays, _literal_loads, base_memory_loads, _memory_accesses = HELPER['trace_stores'](nso, len(strings))
    HELPER['verify_literal_pool_safety'](nso, image)
    original_image = bytes(image)
    slots, selector_counts = collect_targets(arrays, nameplates, nonstory)
    if extra_slots:
        existing = {(item['array_pc'], item['slot']) for item in slots}
        arrays_by_pc = {array['pc']: array for array in arrays}
        for item in extra_slots:
            selector = (item['array_pc'], item['slot'])
            if selector in existing:
                raise ValueError(f'Duplicate extra native selector: {selector!r}')
            if arrays_by_pc.get(selector[0], {}).get('values', {}).get(str(selector[1])) != item['source']:
                raise ValueError(f'Extra native selector source differs: {selector!r}')
            if TOKEN_PATTERN.findall(item['source']) != TOKEN_PATTERN.findall(item['target']):
                raise ValueError(f'Extra native selector formatting tokens differ: {selector!r}')
            existing.add(selector)
            slots.append(dict(item))
            selector_counts[item['kind']] = selector_counts.get(item['kind'], 0) + 1
    patched_metadata, string_ids, appended_values = HELPER['metadata_with_literals'](metadata, [item['target'] for item in slots])
    patched_strings = HELPER['literals'](patched_metadata)
    actions, groups, target_by_load_pc = build_actions(image, strings, patched_strings, string_ids, traced_arrays, base_memory_loads, slots)
    page_by_base, page_tokens, pages = allocate_groups(groups, HELPER['LITERAL_POOL_START'], HELPER['LITERAL_POOL_END'])
    token_addresses = {}
    for page in pages:
        page_start = page['pool_start']
        for index, token in enumerate(sorted(page_tokens[page['page']])):
            token_addresses[page['page'], token] = page_start + index * 8
    for (page, token), address in token_addresses.items():
        struct.pack_into('<Q', image, address, token)
    for base_pc, page in page_by_base.items():
        instruction = struct.unpack_from('<I', image, base_pc)[0]
        register = instruction & 31
        struct.pack_into('<I', image, base_pc, HELPER['encode_adrp'](base_pc, page, register))
    for load_pc, action in actions.items():
        page = page_by_base[action['base_definition_pc']]
        address = token_addresses[page, action['token_value']]
        instruction = struct.unpack_from('<I', image, load_pc)[0]
        struct.pack_into('<I', image, load_pc, HELPER['encode_ldr_offset'](instruction, address - page))
        action['target_literal_address'] = address
        action['target_page'] = page
    patch_ranges = [(address, address + 8) for address in token_addresses.values()]
    patch_ranges.extend(((base_pc, base_pc + 4) for base_pc in page_by_base))
    patch_ranges.extend(((load_pc, load_pc + 4) for load_pc in actions))
    merged_patch_ranges = []
    for range_start, range_end in sorted(patch_ranges):
        if merged_patch_ranges and range_start <= merged_patch_ranges[-1][1]:
            merged_patch_ranges[-1] = (merged_patch_ranges[-1][0], max(range_end, merged_patch_ranges[-1][1]))
        else:
            merged_patch_ranges.append((range_start, range_end))
    last_checked = 0
    for range_start, range_end in merged_patch_ranges:
        if original_image[last_checked:range_start] != image[last_checked:range_start]:
            raise ValueError(f'Unexpected memory edit before patch range {range_start:#x}')
        last_checked = range_end
    if original_image[last_checked:] != image[last_checked:]:
        raise ValueError('Unexpected memory edit after the final patch range')
    rebuilt = HELPER['rebuild_nso'](nso, image)
    readback_image, readback_arrays, _readback_literals, readback_base_loads, _readback_accesses = HELPER['trace_stores'](rebuilt, len(patched_strings))
    if bytes(readback_image) != bytes(image):
        raise ValueError('Rebuilt NSO memory image differs from the staged image')
    readback_loads_by_pc = {}
    for base_pc, loads in readback_base_loads.items():
        for load in loads:
            if load['load_pc'] not in actions:
                continue
            current = (load['address'], load['raw_value'], base_pc)
            previous = readback_loads_by_pc.get(load['load_pc'])
            if previous and previous != current:
                raise ValueError(f'Readback load PC has conflicting values: {load!r}')
            readback_loads_by_pc[load['load_pc']] = current
    for load_pc, action in actions.items():
        actual = readback_loads_by_pc.get(load_pc)
        if not actual:
            raise ValueError(f'Redirected qword load missing after readback: {load_pc:#x}')
        if actual[0] != action['target_literal_address']:
            raise ValueError(f'Redirected qword address failed readback: {action!r}')
        if actual[1] != action['token_value']:
            raise ValueError(f'Redirected qword token failed readback: {action!r}')
        if action['token_id'] is not None:
            if HELPER['decode_text_token'](actual[1], len(patched_strings)) != action['token_id']:
                raise ValueError(f'Metadata literal ID failed readback: {action!r}')
            if patched_strings[action['token_id']] != action['target_text']:
                raise ValueError(f'Metadata literal text failed readback: {action!r}')
    checked_native_strings = verify_arrays(arrays, readback_arrays, patched_strings, slots)
    target_details = []
    for item in slots:
        traces = traced_arrays[item['array_pc']]['stores'][item['slot']]
        item_loads = sorted({trace['literal_load_pc'] for trace in traces})
        item['target_literal_addresses'] = sorted({actions[load_pc]['target_literal_address'] for load_pc in item_loads})
        item['target_id'] = string_ids[item['target']]
        item['target_token_hex'] = f"{RUNTIME_TOKEN_PREFIX | item['target_id'] << 1:016x}"
        target_details.append(item)
    preserved_loads = sum((not action['is_translated_target'] for action in actions.values()))
    report = {'title_id': '010090802801A000', 'source_main_path': str(HELPER['MAIN_SOURCE']), 'source_metadata_path': str(HELPER['METADATA_SOURCE']), 'source_main_sha256': main_sha256, 'patched_main_sha256': sha256_bytes(rebuilt), 'source_metadata_sha256': metadata_sha256, 'patched_metadata_sha256': sha256_bytes(patched_metadata), 'source_native_array_inventory_sha256': arrays_sha256, 'source_build_id': nso[64:96].hex(), 'input_literal_count': len(strings), 'output_literal_count': len(patched_strings), 'new_unique_literals': len(appended_values), 'target_selector_count': len(slots), 'target_selector_counts': selector_counts, 'target_load_pc_count': len(target_by_load_pc), 'redirected_base_definition_count': len(page_by_base), 'redirected_qword_load_count': len(actions), 'preserved_non_target_qword_load_count': preserved_loads, 'literal_token_pool': {'start': HELPER['LITERAL_POOL_START'], 'end_exclusive': HELPER['LITERAL_POOL_END'], 'capacity_qwords': (HELPER['LITERAL_POOL_END'] - HELPER['LITERAL_POOL_START']) // 8, 'global_unique_action_qwords': len({action['token_value'] for action in actions.values()}), 'per_page': pages}, 'checked_native_array_count': len(arrays), 'checked_native_string_slot_count': checked_native_strings, 'target_selectors': target_details, 'redirected_qword_load_details': [{'load_pc': action['load_pc'], 'base_definition_pc': action['base_definition_pc'], 'target_literal_address': action['target_literal_address'], 'target_page': action['target_page'], 'token_value': action['token_value'], 'token_id': action['token_id'], 'target_text': action['target_text'], 'is_translated_target': action['is_translated_target']} for action in sorted(actions.values(), key=lambda item: item['load_pc'])], 'runtime_tested': False, 'verification': f'Built from the original NSO and metadata; re-traced each redirected qword load, all {len(slots)} target selectors, every original native string array, and unchanged memory outside explicit patch ranges.'}
    output_root.mkdir(parents=True)
    (output_root / 'main').write_bytes(rebuilt)
    (output_root / 'global-metadata.dat').write_bytes(patched_metadata)
    (output_root / 'redirect_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def verify_candidate(output_root: Path) -> dict:
    report_path = output_root / 'redirect_report.json'
    main_path = output_root / 'main'
    metadata_path = output_root / 'global-metadata.dat'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    patched_main = main_path.read_bytes()
    patched_metadata = metadata_path.read_bytes()
    if sha256_bytes(patched_main) != report['patched_main_sha256']:
        raise ValueError('Candidate main hash mismatch')
    if sha256_bytes(patched_metadata) != report['patched_metadata_sha256']:
        raise ValueError('Candidate metadata hash mismatch')
    if report['source_main_sha256'] != EXPECTED_MAIN_SHA256:
        raise ValueError('Candidate report does not identify the original main')
    if report['source_metadata_sha256'] != EXPECTED_METADATA_SHA256:
        raise ValueError('Candidate report does not identify the original metadata')
    original_metadata, original_strings, arrays, _nameplates, _nonstory = HELPER['load_inputs']()
    if sha256_bytes(original_metadata) != EXPECTED_METADATA_SHA256:
        raise ValueError('Original metadata input changed before verification')
    patched_strings = HELPER['literals'](patched_metadata)
    reported_selector_count = int(report.get('target_selector_count', -1))
    if reported_selector_count < 560 or len(report['target_selectors']) != reported_selector_count:
        raise ValueError('Candidate report has an invalid target selector count')
    patched_image, readback_arrays, _, readback_base_loads, _ = HELPER['trace_stores'](patched_main, len(patched_strings))
    expected_selectors = {(item['array_pc'], item['slot']): item['target'] for item in report['target_selectors']}
    if len(expected_selectors) != reported_selector_count:
        raise ValueError('Candidate report repeats selector keys')
    for selector, target in expected_selectors.items():
        array_pc, slot = selector
        traces = readback_arrays.get(array_pc, {}).get('stores', {}).get(slot, [])
        if not traces:
            raise ValueError(f'Candidate selector is missing after readback: {selector!r}')
        ids = {trace['literal_id'] for trace in traces}
        if len(ids) != 1 or patched_strings[next(iter(ids))] != target:
            raise ValueError(f'Candidate target text failed readback: {selector!r}')
    readback_loads_by_pc = {}
    for base_pc, loads in readback_base_loads.items():
        for load in loads:
            readback_loads_by_pc[load['load_pc']] = (load['address'], load['raw_value'], base_pc)
    for action in report['redirected_qword_load_details']:
        actual = readback_loads_by_pc.get(action['load_pc'])
        if not actual:
            raise ValueError(f"Candidate load missing after test readback: {action['load_pc']:#x}")
        if actual[0] != action['target_literal_address']:
            raise ValueError(f'Candidate pool address mismatch: {action!r}')
        if actual[1] != action['token_value']:
            raise ValueError(f'Candidate pool token mismatch: {action!r}')
        token_id = HELPER['decode_text_token'](actual[1], len(patched_strings))
        if token_id != action['token_id']:
            raise ValueError(f'Candidate metadata token ID mismatch: {action!r}')
        if token_id is not None and patched_strings[token_id] != action['target_text']:
            raise ValueError(f'Candidate metadata token text mismatch: {action!r}')
    checked_strings = verify_arrays(arrays, readback_arrays, patched_strings, report['target_selectors'])
    return {'target_selector_count': len(expected_selectors), 'redirected_qword_load_count': len(report['redirected_qword_load_details']), 'checked_native_array_count': len(arrays), 'checked_native_string_slot_count': checked_strings, 'main_sha256': report['patched_main_sha256'], 'metadata_sha256': report['patched_metadata_sha256'], 'runtime_tested': False}
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=OUTPUT_DEFAULT)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        result = verify_candidate(args.output)
    else:
        result = build(args.output)
    print(json.dumps(result, ensure_ascii=True, indent=2))
