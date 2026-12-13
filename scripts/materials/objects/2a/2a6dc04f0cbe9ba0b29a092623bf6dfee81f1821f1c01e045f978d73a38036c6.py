"""Read-only dictionary terminology and native-consumer geometry review.

Writes one independent report. It never edits proposals or native resources.
The Squirrel 2-style bytecode is parsed with the existing structural parser;
its Squirrel 3 mnemonic table is not trusted for arithmetic/branch semantics.
"""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = AUDIT / 'dictionary_final_semantic_geometry_review_20261204.json'
FONT_ROOT = WORK / 'production_fonts_20261204_r3'
PARSER = Path(_ptp_config.value('input_9c71bfd9c8'))
sys.path.insert(0, str(PARSER.parent))
import sqparse
DECISIONS = _ptp_config.value('decisions_262654301e')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parse(path):
    reader = sqparse.Reader(Path(path).read_bytes(), 10)
    root = sqparse.parse_func(reader)
    return (root, {f.name[1]: f for f in root.funcs})

def snippet(func, start, end):
    output = []
    for index in range(start, end + 1):
        op, a1, a0, a2, a3 = func.instr[index]
        record = {'instruction': index, 'file_offset': func.instr_pos + 8 * index, 'opcode_hex': f'0x{op:02x}', 'a1': a1, 'a0': a0, 'a2': a2, 'a3': a3}
        if op in (1, 8, 9) and 0 <= a1 < len(func.literals):
            record['literal'] = list(func.literals[a1])
        if op == 4:
            record['first_literal'] = list(func.literals[a1])
            record['second_literal'] = list(func.literals[a3])
        if op == 3:
            record['float32'] = struct.unpack('<f', struct.pack('<I', a1))[0]
        if op == 17 and a3 in (42, 43, 45, 47):
            record['arithmetic_operator_in_this_title'] = chr(a3)
        output.append(record)
    return output

def function_named(root, name):
    todo = [root]
    matches = []
    while todo:
        f = todo.pop()
        todo.extend(f.funcs)
        if f.name[1] == name:
            matches.append(f)
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one {name}, found {len(matches)}')
    return matches[0]

def fonts():
    checkpoint = read(FONT_ROOT / 'build_checkpoint.json')
    assert checkpoint['status'] == 'PASS' and checkpoint['completed_count'] == 36
    resources = {x['resource']: x for x in checkpoint['resources']}
    codes = {}
    identities = []
    for slot in range(6):
        for size in (16, 24):
            name = f'textfont{slot}_{size}_0'
            item = resources[name]
            if sha(item['psb']) != item['sha256']:
                raise ValueError(f'Font hash drift: {name}')
            path = FONT_ROOT / name / 'readback' / f'{name}.json'
            codes[slot, size] = read(path)['code']
            identities.append({'resource': name, 'compiled_psb_sha256': item['sha256'], 'readback_json_sha256': sha(path)})
    return (codes, identities)

def main():
    config_path = WORK / 'plain/config_psb/specialdictionary.json'
    script_path = WORK / 'plain/script_psb/specialdictionary.psb'
    aux_path = AUDIT / 'aux_translation_proposals.json'
    inventory_path = AUDIT / 'visible_surface_inventory.json'
    story_path = AUDIT / 'story_translation_match_audit_20261204.json'
    watched = [config_path, script_path, aux_path, inventory_path, story_path]
    before_hashes = {str(p): sha(p) for p in watched}
    config = read(config_path)['dic']
    aux = read(aux_path)
    inventory = read(inventory_path)
    story = read(story_path)['proposals']
    terms, readings, definitions = ({}, {}, {})
    for item in aux['items']:
        match = re.search('dic\\.data\\[(\\d+)\\]', item.get('location', ''))
        if match:
            target = terms if item['surface'] == 'dictionary_term' else readings if item['surface'] == 'dictionary_reading' else None
            if target is not None:
                target[int(match[1])] = item
    for item in inventory['items']:
        if item['surface'] == 'dictionary_entry':
            index = int(re.search('dic\\.data\\[(\\d+)\\]', item['location'])[1])
            definitions[index] = item
    assert {i for i, item in terms.items() if item.get('review_required')} == set(DECISIONS)
    assert len(terms) == 329 and len(readings) == len(definitions) == 319
    root, fs = parse(script_path)
    assert len(fs['updateList'].instr) == 84 and len(fs['update'].instr) == 69
    assert len(fs['openSub'].instr) == 525
    assert fs['open'].instr[2] == (2, 0, 5, 0, 0)
    assert fs['updateList'].instr[48] == (2, 100, 9, 0, 0)
    assert fs['updateList'].instr[52] == (3, 1120403456, 9, 0, 0)
    assert fs['update'].instr[49] == (3, 1132920832, 6, 0, 0)
    assert fs['update'].instr[43] == (2, 16, 9, 0, 0)
    assert fs['update'].instr[52][-1] == 45
    assert fs['update'].instr[61][-1] == 47
    assert fs['update'].instr[62][-1] == 42
    assert config['font'] == {'data': 16.0, 'key': 16.0, 'large': 24.0, 'yomi': 18.0}
    assert config['coord']['data']['w'] == 272 and config['coord']['data']['h'] == 128
    baselayer, _ = parse(WORK / 'plain/script_psb/baselayer.psb')
    find_font = function_named(baselayer, '_findFont')
    override, _ = parse(WORK / 'plain/script_psb/override.psb')
    switch_font = function_named(override, 'switchFont')
    assert ('str', 'textfont%d_24_%d') in switch_font.literals
    assert ('str', 'textfont%d_16_%d') in switch_font.literals
    codes, font_identities = fonts()

    def width(text, slot, size, scale=1):
        code = codes[slot, size]
        missing = sorted({c for c in text if c not in '\t\r\n' and c not in code})
        if missing:
            raise ValueError(f'Missing glyphs in {slot}/{size}: {missing}')
        return sum((float(code[c]['width']) for c in text if c not in '\t\r\n')) * scale
    semantic = []
    for index, decision in DECISIONS.items():
        source = config['data'][index]
        term, reading = (terms[index], readings[index])
        assert term['source'] == source['key'] and term['target'] == decision['term']
        definition = definitions[index]
        assert definition['source'] == source['data']
        evidence = []
        hit_counts = {}
        for alias in decision['aliases']:
            hits = [(position, item) for position, item in enumerate(story) if alias in item['source']]
            hit_counts[alias] = len(hits)
            for position, item in hits[:3]:
                prefix = item['location'].split(':texts[')[0]
                neighbors = [x for x in story[max(0, position - 1):position + 2] if x['location'].split(':texts[')[0] == prefix]
                evidence.append({'alias': alias, 'location': item['location'], 'source': item['source'], 'target': item['target_candidate'], 'same_scene_neighbors': [{'location': x['location'], 'source': x['source'], 'target': x['target_candidate']} for x in neighbors if x['location'] != item['location']]})
        semantic.append({'index': index, 'location': term['location'], 'source_term': source['key'], 'source_reading': source['yomi'], 'current_term': term['target'], 'recommended_term': decision['term'], 'term_decision': 'KEEP', 'can_clear_term_review_flag_after_parent_review': True, 'reason': decision['reason'], 'original_definition': source['data'], 'definition_translation_candidates': definition['translation_candidates'], 'current_reading': reading['target'], 'recommended_reading': decision.get('reading_proposal', reading['target']), 'reading_decision': 'PROPOSE_CORRECTION' if 'reading_proposal' in decision else 'KEEP', 'reading_reason': decision.get('reading_reason', '按保留的中文词头读普通话，无须改动此条拼音。'), 'story_hit_counts': hit_counts, 'story_evidence': evidence})
    geometry_items = []
    list_compressed, reading_compressed = (set(), set())
    missing_definitions = []
    flat_definition_overwidth = []
    severe_reading_compression = []
    for index, term in sorted(terms.items()):
        item = {'index': index, 'source_term': term['source'], 'target_term': term['target'], 'is_kana_section_header': 'head' in config['data'][index]}
        variants = []
        for slot in range(6):
            key_width = width(term['target'], slot, 16)
            key_factor = min(1, 100 / key_width) if key_width else 1
            row = {'font_slot': slot, 'key_16px_uncompressed_advance': key_width, 'list_script_scale_x_multiplier': key_factor, 'list_after_script_advance': key_width * key_factor}
            if key_factor < 1:
                list_compressed.add(index)
            if index in readings:
                heading_width = width(term['target'], slot, 24)
                yomi_width = width(readings[index]['target'], slot, 24, 18 / 24)
                available = 270 - heading_width
                ratio = min(1, available / yomi_width) if yomi_width else 1
                row.update({'heading_24px_advance': heading_width, 'reading_18px_uncompressed_advance': yomi_width, 'reading_available_advance_after_heading': available, 'reading_script_scale_x_multiplier': ratio, 'reading_final_font_scale_x': 18 / 24 * ratio, 'reading_font_scale_y': 18 / 24, 'reading_modeled_post_script_advance': yomi_width * ratio, 'heading_plus_gap_plus_reading_modeled_advance': heading_width + 16 + yomi_width * ratio, 'reading_after_script_right_x': config['coord']['large']['x'] + heading_width + 16 + yomi_width * ratio, 'nonpositive_reading_budget': available <= 0})
                if ratio < 1:
                    reading_compressed.add(index)
                if ratio < 0.65:
                    severe_reading_compression.append({'index': index, 'term': term['target'], 'reading': readings[index]['target'], 'font_slot': slot, 'x_compression_ratio': ratio})
            variants.append(row)
        item['font_variants'] = variants
        if index in readings:
            item['target_reading'] = readings[index]['target']
        if index in definitions:
            entry = definitions[index]
            candidates = entry['translation_candidates']
            if len(candidates) != 1:
                missing_definitions.append(index)
                item['definition_status'] = 'NOT_UNIQUE'
            else:
                donor = candidates[0]['translation']
                header = re.match('^【([^】]+)】', donor)
                body = donor[header.end():] if header else donor
                line_widths = [max((width(line, slot, 16) for slot in range(6))) for line in body.split('\n')]
                max_width = max(line_widths, default=0)
                if max_width > 272:
                    flat_definition_overwidth.append(index)
                item['definition_diagnostic'] = {'candidate_row_id': candidates[0]['id'], 'database_header': header.group(1) if header else None, 'body_candidate_without_database_header': body, 'current_candidate_explicit_rows': len(body.split('\n')), 'maximum_advance_per_explicit_row': max_width, 'unwrapped_total_advance': max((width(body, slot, 16) for slot in range(6))), 'advance_capacity_lower_bound_rows': max(1, math.ceil(max((width(body, slot, 16) for slot in range(6))) / 272)), 'original_japanese_explicit_rows': len(entry['source'].split('\n')), 'original_continuation_indent_chars': [len(s) - len(s.lstrip('\t ')) for s in entry['source'].split('\n')], 'requires_explicit_wrap_or_native_wrap_evidence': max_width > 272, 'acceptance_status': 'UNVERIFIED_NATIVE_CONSOLE_WRAP_AND_LINE_PITCH'}
        geometry_items.append(item)
    additional_polyphone_risks = []
    extra_reading_review = _ptp_config.value('extra_reading_review_dba527a8b8')
    for index, reading in sorted(readings.items()):
        if '将' in terms[index]['target']:
            status, suggested, note = extra_reading_review[index]
            additional_polyphone_risks.append({'index': index, 'term': terms[index]['target'], 'reading': reading['target'], 'status': status, 'proposed_reading': suggested, 'original_definition': config['data'][index].get('data'), 'note': note})
    local_lexicon_evidence = []
    sys.path.insert(0, str(AUDIT / 'local_pypinyin'))
    from pypinyin.phrases_dict import phrases_dict
    for phrase in ('天兵天将', '将军', '大将', '上将'):
        local_lexicon_evidence.append({'phrase': phrase, 'dictionary_syllables': phrases_dict.get(phrase), 'scope': 'local pronunciation lexicon corroboration only, not a translation API or proof of Japanese proper-name Mandarin usage'})
    consumer = {'font_variant': 'specialdictionary.open calls switchFont(curFontFace, 0): shadow-off variant; face remains user-selected 0..5', 'font_selection': {'registered_main_sizes_in_order': [24, 16], 'algorithm_from_findFont': 'walk registered sizes, retain the last entry with native size >= requested; fall back to final entry when none match', 'key': {'requested_px': 16, 'native_psb_px': 16, 'base_scale': 1}, 'large_heading': {'requested_px': 24, 'native_psb_px': 24, 'base_scale': 1}, 'pinyin': {'requested_px': 18, 'native_psb_px': 24, 'base_scale': 0.75}, 'definition': {'requested_px': 16, 'native_psb_px': 16, 'base_scale': 1}}, 'list_key': {'native_widget': 'Indicator', 'coord': config['coord']['list'], 'width_rule': 'after print(key), if width > 100, fontScaleX *= 100 / width', 'scripted_max_advance': 100, 'automatic_wrap': 'No width/height constructor argument or wrap setting is supplied to Indicator; script uses horizontal compression instead of adding rows.'}, 'large_heading': {'native_widget': 'Indicator', 'coord': config['coord']['large'], 'own_width_limit': None, 'automatic_wrap': 'No explicit wrap or max-width setting in this consumer.'}, 'reading': {'native_widget': 'Indicator', 'initial_coord': config['coord']['yomi'], 'actual_updated_x': 'large.x + large.width + 16; coord.yomi.x is only the initial position', 'actual_y': config['coord']['yomi']['y'], 'available_width_rule': '270 - large.width', 'scale_rule': 'reset scaleX to 18 / nativeFontSize; print(yomi); if width exceeds available, scaleX *= available / width', 'automatic_wrap': 'No explicit wrap setting; this consumer compresses long readings horizontally.'}, 'definition': {'native_widget': 'Console', 'coord': config['coord']['data'], 'constructor_size': [272, 128], 'font_px': 16, 'print_source': 'selected entry.data', 'explicit_auto_wrap_setting': None, 'native_auto_wrap_default': 'UNKNOWN', 'explicit_line_pitch_or_spaceY': None, 'native_line_pitch': 'UNKNOWN', 'indent_tab_semantics': 'UNKNOWN: source fields contain one leading tab on first line and usually five on continuation lines; width diagnostics do not assert their native visual interpretation.', 'acceptance': 'NOT VERIFIED: 272x128 Console allocation is proven, but its native wrap/scroll/pitch behavior has not been executed or independently traced.'}, 'source_revision_bytecode_caveat': 'sqparse.py provides structure only. Its Squirrel 3 OPNAMES table labels several instructions incorrectly for this title; retained raw operands and literal references are authoritative. In this stream opcode 0x11 uses ASCII operator in arg3 (/, *, +, -).', 'evidence': {'open_force_variant_zero': snippet(fs['open'], 0, 3), 'resolve_fonts': snippet(fs['openSub'], 51, 74), 'create_list_indicator': snippet(fs['openSub'], 90, 108), 'create_heading_and_reading': snippet(fs['openSub'], 141, 192), 'create_definition_console': snippet(fs['openSub'], 193, 218), 'list_horizontal_compression': snippet(fs['updateList'], 36, 61), 'reading_scale_position_and_compression': snippet(fs['update'], 18, 63), 'find_font_selection': snippet(find_font, 0, 24), 'registered_font_paths_and_sizes': snippet(switch_font, 22, 42)}}
    after_hashes = {str(p): sha(p) for p in watched}
    assert before_hashes == after_hashes, 'Read-only review changed an input'
    report = {'date': '2026-12-04', 'scope': 'ten flagged dictionary headwords plus all current dictionary widths', 'status': 'SEMANTIC_PROPOSALS_COMPLETE_GEOMETRY_HAS_NATIVE_UNKNOWNS', 'summary': {'flagged_terms_reviewed': 10, 'recommended_unchanged_terms': 10, 'reading_correction_proposals': sum((x['reading_decision'] == 'PROPOSE_CORRECTION' for x in semantic)), 'additional_reading_correction_proposals_outside_ten_flagged_terms': 1, 'list_terms_measured': len(terms), 'readings_measured': len(readings), 'definition_candidates_measured': len(definitions) - len(missing_definitions), 'list_terms_horizontally_compressed_by_native_script': len(list_compressed), 'readings_horizontally_compressed_by_native_script': len(reading_compressed), 'readings_with_some_slot_x_compression_below_0_65': len({x['index'] for x in severe_reading_compression}), 'flat_definition_candidates_exceeding_272_advance': len(flat_definition_overwidth), 'definitions_with_unknown_native_wrap_and_pitch': len(definitions), 'can_claim_complete_dictionary_layout_pass': False, 'input_file_changes': 0, 'runtime_tested': False}, 'semantic_reviews': semantic, 'additional_multi_reading_character_risks': additional_polyphone_risks, 'local_pronunciation_lexicon_crosscheck': local_lexicon_evidence, 'display_consumer': consumer, 'width_measurement_basis': {'font_root': str(FONT_ROOT), 'font_resources': font_identities, 'assumption': 'sum actual compiled/readback glyph width advances; no kerning. Native Indicator.width equivalence is not runtime-tested. All six face choices, variant 0 only, are measured.', 'definition_candidate_limit': 'Definitions are the unique current database donor body with its 【headword】 removed, not final written/rewrapped PSB. An overwide flat candidate is a wrap requirement, not proof the native Console clips it.', 'pinyin_correction_proposal_is_not_applied_to_width_input': True}, 'severe_reading_compression_diagnostics': severe_reading_compression, 'definition_candidates_requiring_wrap_evidence_indices': flat_definition_overwidth, 'items': geometry_items, 'inputs': [{'path': str(p), 'sha256': before_hashes[str(p)]} for p in watched] + [{'path': str(PARSER), 'sha256': sha(PARSER)}, {'path': str(WORK / 'plain/script_psb/baselayer.psb'), 'sha256': sha(WORK / 'plain/script_psb/baselayer.psb')}, {'path': str(WORK / 'plain/script_psb/override.psb'), 'sha256': sha(WORK / 'plain/script_psb/override.psb')}], 'review_script_sha256': sha(__file__), 'proposals_modified': False, 'game_resources_written': False, 'runtime_tested': False}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['summary'], ensure_ascii=False, indent=2))
    print(str(OUTPUT))
if __name__ == '__main__':
    main()
