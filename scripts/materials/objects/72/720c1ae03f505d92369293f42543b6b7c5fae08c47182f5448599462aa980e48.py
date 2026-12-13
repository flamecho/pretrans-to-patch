"""Expand reviewed visible names into minimal row[1]-only native edits."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
import re
from collections import Counter
from pathlib import Path
import plan_story_soft_wraps_20261204 as p
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
INPUT = AUDIT / 'nameplate_display_translation_proposals_20261204.json'
OUTPUT = AUDIT / 'nameplate_display_field_proposals_20261204.json'

def main():
    global OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    OUTPUT = args.output
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    proposals = p.read_json(INPUT)
    mappings = {x['source']: x for x in proposals['items']}
    if len(mappings) != 81 or mappings['彩雪○']['target'] is not None:
        raise ValueError('Reviewed name mappings drifted')
    documents, source_hashes = ({}, {})
    scene_lookup = {}
    for file in sorted((WORK / 'plain/scenario_psb').glob('*.txt.json')):
        member = file.name.removesuffix('.json')
        doc = p.read_json(file)
        documents[member] = doc
        source_hashes[str(file)] = p.sha(file)
        for i, scene in enumerate(doc['scenes']):
            identity = (member, scene['label'])
            if identity in scene_lookup:
                raise ValueError('Duplicate source scene identity')
            scene_lookup[identity] = i
    locations_seen, targets, coverage, dynamic_locations = (set(), [], [], [])
    for source, proposal in mappings.items():
        for occurrence in proposal['locations']:
            location = occurrence['location']
            if location in locations_seen:
                raise ValueError('Duplicate reviewed nameplate occurrence')
            locations_seen.add(location)
            match = re.fullmatch('([^:]+):([^:]+):texts\\[(\\d+)\\]', location)
            if match is None:
                raise ValueError(f'Unexpected nameplate selector: {location}')
            member, label, row_i = (match[1], match[2], int(match[3]))
            scene_i = scene_lookup[member, label]
            row = documents[member]['scenes'][scene_i]['texts'][row_i]
            effective = row[1] if row[1] is not None else row[0]
            if effective != source or row[0] != occurrence['internal_name_key']:
                raise ValueError(f'Source nameplate assertion failed: {location}')
            if source == '彩雪○':
                if row[1] is not None or proposal['action'] != 'PRESERVE_DISP_NULL_DYNAMIC_PLAYER_NAME':
                    raise ValueError('Dynamic player name must retain null display override')
                dynamic_locations.append(location)
                continue
            target = proposal['target']
            if not isinstance(target, str) or not target or '\n' in target:
                raise ValueError('Invalid translated nameplate')
            if any((c in target for c in '\r\t')):
                raise ValueError('Unexpected nameplate control whitespace')
            coverage.append({'location': location, 'source_effective_display': source, 'target': target, 'preserve_null_for_already_correct_name': row[1] is None and source == target})
            if target == source:
                continue
            targets.append({'member': member, 'path': ['scenes', scene_i, 'texts', row_i, 1], 'location': location, 'source': row[1], 'target': target, 'source_effective_display': source, 'preserved_name_lookup_key': row[0], 'preserved_voice': row[3], 'provenance': proposal['provenance']})
    expected, dynamic_retail, voice_keys = (set(), 0, 0)
    for member, doc in documents.items():
        for scene in doc['scenes']:
            for i, row in enumerate(scene.get('texts', [])):
                effective = row[1] if row[1] is not None else row[0]
                if isinstance(effective, str) and effective.strip():
                    expected.add(f"{member}:{scene['label']}:texts[{i}]")
                if member.startswith('s_') and row[0] == '彩雪○' and (row[1] is None):
                    dynamic_retail += 1
                if isinstance(row[3], list):
                    voice_keys += 1
    if expected != locations_seen:
        raise ValueError(f'Nameplate coverage differs: missing={len(expected - locations_seen)}, excess={len(locations_seen - expected)}')
    if dynamic_retail != 5822:
        raise ValueError('Retail dynamic player-name row count drift')
    report = {'date': '2026-12-04', 'status': 'PASS', 'input': str(INPUT), 'input_sha256': p.sha(INPUT), 'source_member_hashes': source_hashes, 'mapping_count': len(mappings), 'visible_occurrences_covered': len(expected), 'minimal_display_field_edits': len(targets), 'already_correct_static_occurrences_retained': len(coverage) - len(targets), 'dynamic_player_occurrences_preserved': len(dynamic_locations), 'retail_dynamic_player_occurrences_preserved': dynamic_retail, 'raw_voice_list_rows_scanned': voice_keys, 'lookup_key_or_voice_changes': 0, 'unresolved_count': 0, 'font_extension_still_required': sorted({c for x in mappings.values() for c in x.get('missing_characters_in_current_production_fonts', [])}), 'runtime_tested': False, 'items': targets, 'no_edit_visible_coverage': [x for x in coverage if x['source_effective_display'] == x['target']], 'dynamic_player_locations_keep_disp_null': dynamic_locations}
    with OUTPUT.open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write('\n')
    reread = p.read_json(OUTPUT)
    if reread != report:
        raise ValueError('Written nameplate field ledger differs')
    print(json.dumps({k: v for k, v in report.items() if k not in ['items', 'source_member_hashes', 'no_edit_visible_coverage', 'dynamic_player_locations_keep_disp_null']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
