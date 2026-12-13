"""Merge the complete outline review and freeze a monotonic glyph corpus."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
import plan_story_soft_wraps_20261204 as planner
import build_translated_structured_archives_20261204 as archives
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
QUEUE = AUDIT / 'outline_translation_queue_20261204.json'
BATCHES = [AUDIT / 'outline_translation_proposals_20261204_batch_000_099.json', AUDIT / 'outline_translation_batch_100_224_20261204.json', AUDIT / 'outline_translation_batch_225_354_20261204.json']
OUTLINE = AUDIT / 'outline_translation_field_proposals_20261204.json'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'
BASE_CORPUS = AUDIT / 'production_font_corpus_20261204_r2.json'
REPORT = AUDIT / 'outline_complete_freeze_validation_20261204.json'

def main():
    for path in [OUTLINE, CORPUS, REPORT]:
        if path.exists():
            raise FileExistsError(path)
    queue = planner.read_json(QUEUE)
    if queue['unique_count'] != 359 or queue['records'] != 374:
        raise ValueError('Frozen source outline inventory changed')
    source_by_index = {x['index']: x for x in queue['items']}
    reviewed = {}
    batch_hashes = {}
    for file in BATCHES:
        batch_hashes[str(file)] = planner.sha(file)
        batch = planner.read_json(file)
        if batch['source_queue_sha256'] != planner.sha(QUEUE):
            raise ValueError('Review batch refers to another source outline queue')
        for item in batch['items']:
            i = item['index']
            if i in reviewed or i not in source_by_index:
                raise ValueError('Duplicate/unexpected outline index')
            original = source_by_index[i]
            if item['source'] != original['source'] or item['locations'] != original['locations']:
                raise ValueError('Outline source or stable occurrence list changed')
            if not item['reason'] or not item.get('provenance'):
                raise ValueError('Missing manual semantic review/provenance')
            lines = item['lines']
            if not 1 <= len(lines) <= 3 or any((not line for line in lines)):
                raise ValueError(f'Outline does not fit native three-row page: {i}')
            if ''.join(lines) != item['target_baseline'] or '\n'.join(lines) != item['target']:
                raise ValueError('Reviewed outline body differs after removing soft breaks')
            if planner.controls(item['target']) != planner.controls(original['source']):
                raise ValueError('Protected source outline controls changed')
            if any((line[0] in planner.PROHIBIT_START for line in lines)):
                raise ValueError('New outline punctuation at row start')
            reviewed[i] = item
    if set(reviewed) != set(source_by_index):
        raise ValueError('The 359 independent outline translations are incomplete')
    docs, source_hashes, actual_locations = ({}, {}, set())
    for file in sorted((WORK / 'plain/scenario_psb').glob('*.txt.json')):
        member = file.name.removesuffix('.json')
        docs[member] = planner.read_json(file)
        source_hashes[str(file)] = planner.sha(file)
        for oi, outline in enumerate(docs[member].get('outlines', [])):
            for ti, row in enumerate(outline.get('texts', [])):
                if isinstance(row[2], str) and row[2].strip():
                    actual_locations.add(f'{member}:outlines[{oi}].texts[{ti}][2]')
    records, seen = ([], set())
    for i, item in sorted(reviewed.items()):
        for location in item['locations']:
            if location in seen:
                raise ValueError('Duplicate source outline record')
            seen.add(location)
            member, path = location.split(':', 1)
            tokens = archives.path_parts(path)
            parent, token = archives.resolve(docs[member], tokens)
            if parent[token] != item['source']:
                raise ValueError('Original JSON outline differs from reviewed source')
            records.append({'member': member, 'path': tokens, 'location': location, 'unique_index': i, 'source': item['source'], 'target': item['target'], 'target_baseline': item['target_baseline'], 'lines': item['lines'], 'source_line_count': item['source_line_count'], 'target_line_count': len(item['lines']), 'reason': item['reason'], 'provenance': item['provenance']})
    if seen != actual_locations or len(records) != 374:
        raise ValueError('Reviewed and native outline occurrence sets differ')
    merged = {'date': '2026-12-04', 'status': 'PASS', 'unresolved_count': 0, 'unique_translations': len(reviewed), 'records': len(records), 'source_queue_sha256': planner.sha(QUEUE), 'review_batch_hashes': batch_hashes, 'source_member_hashes': source_hashes, 'source_record_set_exactly_covered': True, 'source_macro_control_sequence_changes': 0, 'body_changes_after_freezing_and_removing_soft_breaks': 0, 'image_text_translated': False, 'runtime_tested': False, 'items': records}
    corpus = copy.deepcopy(planner.read_json(BASE_CORPUS))
    old_chars = set(corpus['required_characters'])
    required = set(old_chars)
    inputs, added_locations = ({}, {})

    def add(path, items, text_key):
        path = Path(path)
        inputs[str(path)] = planner.sha(path)
        for index, item in enumerate(items):
            text = item.get(text_key)
            if not isinstance(text, str):
                continue
            location = item.get('location', f'{path.name}:item[{index}]')
            for char in text:
                if ord(char) >= 32:
                    required.add(char)
                    if char not in old_chars:
                        added_locations.setdefault(char, set()).add(location)
    config_ledger = WORK / 'production_config_archive_20261204_r1/field_change_ledger.json'
    add(config_ledger, planner.read_json(config_ledger)['items'], 'target')
    for file in [AUDIT / 'story_soft_wrap_plan_20261204_r6.json', AUDIT / 'scene_title_translation_proposals.json', AUDIT / 'nameplate_display_translation_proposals_20261204.json', AUDIT / 'script_visible_translation_proposals_20261204.json']:
        add(file, planner.read_json(file)['items'], 'target')
    for record in records:
        for char in record['target']:
            if ord(char) >= 32:
                required.add(char)
                if char not in old_chars:
                    added_locations.setdefault(char, set()).add(record['location'])
    metadata = WORK / 'production_title_metadata_20261204_r1/metadata_validation.json'
    add(metadata, [{'location': 'PSP_GAME/PARAM.SFO:TITLE', 'target': planner.read_json(metadata)['target_title']}], 'target')
    sys.path.insert(0, _ptp_config.value('input_214df73cbc'))
    from fontTools.ttLib import TTFont
    face_results = {}
    for key, record in corpus['selected_faces'].items():
        if planner.sha(record['path']) != record['sha256']:
            raise ValueError('Accepted font source file hash changed')
        with TTFont(record['path'], lazy=True) as font:
            cmap = font.getBestCmap()
        missing = [c for c in required if ord(c) not in cmap or cmap[ord(c)] == '.notdef']
        if missing:
            raise ValueError(f'Accepted face cannot cover new visible characters: {key}/{missing}')
        record.update(missing=[], missing_count=0)
        face_results[key] = {'required': len(required), 'missing': 0}
    text = json.dumps(merged, ensure_ascii=False, indent=2) + '\n'
    outline_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
    inputs[str(OUTLINE)] = outline_hash
    corpus.update(generated=production_stamp(), previous_corpus=str(BASE_CORPUS), previous_corpus_sha256=planner.sha(BASE_CORPUS), previous_required_character_count=len(old_chars), required_characters=''.join(sorted(required, key=ord)), required_character_count=len(required), new_characters=sorted(required - old_chars, key=ord), new_character_locations={c: sorted(v) for c, v in added_locations.items()}, final_visible_surface_inputs=[{'path': k, 'sha256': v} for k, v in inputs.items()], scope='Monotonic accepted corpus plus every final visible config/script/story/outline/nameplate/title target; no Japanese resource keys promoted to visible text.')
    for path, value in [(OUTLINE, merged), (CORPUS, corpus)]:
        with path.open('x', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    if planner.sha(OUTLINE) != outline_hash or planner.read_json(CORPUS) != corpus:
        raise ValueError('Written frozen corpus/outline ledger differs')
    report = {'date': '2026-12-04', 'status': 'PASS', 'unique_outlines': len(reviewed), 'outline_occurrences': len(records), 'source_record_set_changes': 0, 'outline_field_ledger_sha256': outline_hash, 'review_batch_hashes': batch_hashes, 'row_count_exceptions': [{'index': i, 'source_rows': x['source_line_count'], 'target_rows': len(x['lines']), 'reason': x.get('line_count_exception_reason') or x['reason']} for i, x in sorted(reviewed.items()) if x['source_line_count'] != len(x['lines'])], 'required_characters': len(required), 'new_characters': sorted(required - old_chars, key=ord), 'corpus_sha256': planner.sha(CORPUS), 'selected_face_coverage': face_results, 'native_font_incremental_build_still_required': bool(required - old_chars), 'runtime_tested': False}
    with REPORT.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(json.dumps(report, ensure_ascii=False))

def production_stamp():
    from datetime import datetime, timezone, timedelta
    return datetime.now(timezone(timedelta(hours=8))).isoformat()
if __name__ == '__main__':
    main()
