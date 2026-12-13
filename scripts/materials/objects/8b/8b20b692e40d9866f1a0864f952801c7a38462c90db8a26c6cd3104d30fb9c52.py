"""Restore the original proper title in two existing visible Squirrel literals."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import json
import shutil
import struct
from pathlib import Path
import build_script_visible_text_20261204 as script
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_script_literals_20261204_r3'
ROOT = WORK / 'production_script_literals_20261204_r4'
OLD_PROPOSALS = AUDIT / 'script_visible_translation_proposals_20261204_r2.json'
PROPOSALS = AUDIT / 'script_visible_translation_proposals_20261204_r3.json'
TITLE = '雅恋 ～MIYAKO～ あわゆきのうたげ'

def main():
    if ROOT.exists() or PROPOSALS.exists():
        raise FileExistsError('Preserve previous title candidates; do not overwrite')
    old = production.read_json(OLD_PROPOSALS)
    if old['records'] != 54 or len(old['items']) != 54 or len(old['files']) != 8:
        raise ValueError('Frozen supplemental script inventory changed')
    for item in old['files']:
        if production.sha(BASE / item['file']) != item['target_sha256']:
            raise ValueError('Accepted literal baseline hash drift')
    source = BASE / 'override.psb'
    before = source.read_bytes()
    before_functions = dict(script.functions(script.parse(before)))
    changes, edits, decisions = ({}, [], [])
    merged = copy.deepcopy(old)
    expected = {22: ('雅恋 ～MIYAKO～ 淡雪之宴', TITLE), 26: ('雅恋 ～MIYAKO～ 淡雪之宴的安装数据。', TITLE + '的安装数据。')}
    for item in merged['items']:
        if item.get('file') != 'override.psb' or item.get('function_path') != 'main/52:constructor' or item.get('literal_index') not in expected:
            continue
        index = item['literal_index']
        previous, target = expected[index]
        if item['target'] != previous:
            raise ValueError('Title proposal no longer has the expected prior wording')
        obj = before_functions[item['function_path']].literals[index]
        if obj != ('str', previous):
            raise ValueError('Title baseline literal differs')
        encoded = target.encode('utf-8')
        replacement = before[obj.start:obj.start + 4] + struct.pack('<I', len(encoded)) + encoded
        edits.append((obj.start, obj.end, replacement))
        changes[item['function_path'], index] = target
        item.update(target=target, target_utf8_bytes=len(encoded), provenance='用户要求保留原游戏名；仅恢复固有标题，安装数据说明保留中文；未调用翻译API。', original_game_title_preserved=True, title_restore_previous_target=previous)
        decisions.append({'location': item['location'], 'before': previous, 'after': target})
    if len(changes) != 2:
        raise ValueError('Expected exactly the two frozen proper-title literal edits')
    after = before
    for start, end, replacement in sorted(edits, reverse=True):
        after = after[:start] + replacement + after[end:]
    after_functions = dict(script.functions(script.parse(after)))
    if before_functions.keys() != after_functions.keys():
        raise ValueError('Function inventory changed')
    unchanged_literal_count = 0
    for path, previous in before_functions.items():
        current = after_functions[path]
        for key, value in vars(previous).items():
            if key not in ('funcs', 'literals', 'instr_pos', 'tail_start') and getattr(current, key) != value:
                raise ValueError('Native bytecode instructions or function metadata changed')
        if len(current.literals) != len(previous.literals):
            raise ValueError('Literal inventory changed')
        for index, value in enumerate(previous.literals):
            expected_literal = ('str', changes[path, index]) if (path, index) in changes else value
            if current.literals[index] != expected_literal:
                raise ValueError('Unexpected literal changed')
            unchanged_literal_count += (path, index) not in changes
    ROOT.mkdir()
    for item in old['files']:
        shutil.copy2(BASE / item['file'], ROOT / item['file'])
    (ROOT / 'override.psb').write_bytes(after)
    if (ROOT / 'override.psb').read_bytes() != after:
        raise ValueError('Title bytecode written readback differs')
    for item in merged['files']:
        if item['file'] == 'override.psb':
            item.update(target_sha256=production.sha(ROOT / 'override.psb'), target_bytes=len(after), audited_literal_records=item['translated_literals'], translated_literals=item['translated_literals'] - 1, functions_reparsed=len(after_functions), changed_instruction_bytes=0, title_restore_baseline_sha256=production.sha(source), title_restore_literal_changes=2)
        if production.sha(ROOT / item['file']) != item['target_sha256']:
            raise ValueError('Restored title script output differs from manifest')
    if any(('淡雪之宴' in str(x.get('target', '')) for x in merged['items'])):
        raise ValueError('Translated proper-title alias remains in final script proposals')
    merged.update(status='PASS', records=54, audited_literal_records=54, actually_translated_literal_records=sum((x['source'] != x['target'] for x in merged['items'])), original_game_title=TITLE, original_game_title_preserved=True, title_restore_baseline_proposals=str(OLD_PROPOSALS), title_restore_baseline_sha256=production.sha(OLD_PROPOSALS), title_restore_decisions=decisions, script_function_or_instruction_changes=0, runtime_tested=False)
    production.write_json(PROPOSALS, merged)
    if production.read_json(PROPOSALS) != merged:
        raise ValueError('Restored title proposal readback differs')
    report = {'status': 'PASS', 'date': '2026-12-04', 'original_game_title': TITLE, 'title_literal_changes': 2, 'audited_literal_records': 54, 'actually_translated_literal_records': merged['actually_translated_literal_records'], 'other_audited_proposal_targets_unchanged': 52, 'instruction_or_function_metadata_changes': 0, 'other_override_literals_unchanged': unchanged_literal_count, 'other_seven_script_files_byte_identical': True, 'decisions': decisions, 'proposals': str(PROPOSALS), 'proposals_sha256': production.sha(PROPOSALS), 'baseline_proposals_sha256': production.sha(OLD_PROPOSALS), 'output': str(ROOT), 'override_sha256': production.sha(ROOT / 'override.psb'), 'runtime_tested': False}
    production.write_json(ROOT / 'title_restore_validation.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
