"""Apply the five confirmed PSP metadata literals to the accepted bytecode."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import json
import re
import shutil
import struct
from pathlib import Path
import build_script_visible_text_20261204 as script
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_script_literals_20261204_r2'
ROOT = WORK / 'production_script_literals_20261204_r3'
SUPPLEMENT = AUDIT / 'native_psp_visible_supplemental_proposals_20261204.json'
PROPOSALS = AUDIT / 'script_visible_translation_proposals_20261204_r2.json'

def main():
    if ROOT.exists() or PROPOSALS.exists():
        raise FileExistsError('Preserve existing supplemental build evidence')
    old = production.read_json(AUDIT / 'script_visible_translation_proposals_20261204.json')
    extra = production.read_json(SUPPLEMENT)
    if old['records'] != 49 or extra['count'] != 5 or len(extra['items']) != 5:
        raise ValueError('Frozen supplemental inventory differs')
    corpus = production.read_json(AUDIT / 'production_font_corpus_20261204_r3.json')
    required = set(corpus['required_characters'])
    if {c for x in extra['items'] for c in x['target'] if ord(c) >= 32} - required:
        raise ValueError('New metadata requires another native font extension')
    for item in old['files']:
        if production.sha(BASE / item['file']) != item['target_sha256']:
            raise ValueError('Accepted literal baseline hash drift')
    original = WORK / 'plain/script_psb/override.psb'
    source = BASE / 'override.psb'
    if production.sha(original) != extra['source_script_sha256'] or production.sha(source) != extra['production_r1_script_sha256']:
        raise ValueError('PSP supplemental baseline differs')
    before = source.read_bytes()
    before_functions = dict(script.functions(script.parse(before)))
    changes = {}
    edits = []
    for item in extra['items']:
        if item['file'] != 'override.psb':
            raise ValueError('Unexpected supplemental script')
        key = (item['function_path'], item['literal_index'])
        if key in changes:
            raise ValueError('Repeated supplemental literal selector')
        obj = before_functions[key[0]].literals[key[1]]
        if obj != ('str', item['source']):
            raise ValueError('Supplement source literal drift')
        controls = lambda t: re.findall('%[%A-Za-z]|\\$[A-Za-z]', t)
        if controls(obj[1]) != controls(item['target']):
            raise ValueError('Supplement changed protected formatting controls')
        encoded = item['target'].encode('utf-8')
        replacement = before[obj.start:obj.start + 4] + struct.pack('<I', len(encoded)) + encoded
        edits.append((obj.start, obj.end, replacement))
        changes[key] = item['target']
    after = before
    for start, end, replacement in sorted(edits, reverse=True):
        after = after[:start] + replacement + after[end:]
    after_functions = dict(script.functions(script.parse(after)))
    if before_functions.keys() != after_functions.keys():
        raise ValueError('Supplement changed function inventory')
    for path, previous in before_functions.items():
        current = after_functions[path]
        for key, value in vars(previous).items():
            if key not in ('funcs', 'literals', 'instr_pos', 'tail_start') and getattr(current, key) != value:
                raise ValueError(f'Instruction/function metadata changed: {path}/{key}')
        if len(previous.literals) != len(current.literals):
            raise ValueError('Literal inventory changed')
        for i, value in enumerate(previous.literals):
            expected = ('str', changes[path, i]) if (path, i) in changes else value
            if current.literals[i] != expected:
                raise ValueError('Unexpected literal changed')
    shutil.copytree(BASE, ROOT)
    (ROOT / 'override.psb').write_bytes(after)
    if (ROOT / 'override.psb').read_bytes() != after:
        raise ValueError('Supplement bytecode written readback differs')
    merged = copy.deepcopy(old)
    merged.update(status='PASS', records=54, unique_source_translations=len({x['source'] for x in old['items'] + extra['items']}), required_characters_missing_from_current_corpus=[], font_extension_required=False, supplemental_proposals=str(SUPPLEMENT), supplemental_proposals_sha256=production.sha(SUPPLEMENT), corpus_sha256=production.sha(AUDIT / 'production_font_corpus_20261204_r3.json'))
    merged['items'].extend(extra['items'])
    for item in merged['files']:
        if item['file'] == 'override.psb':
            item.update(target_sha256=production.sha(ROOT / 'override.psb'), target_bytes=len(after), translated_literals=item['translated_literals'] + 5, functions_reparsed=len(after_functions), changed_instruction_bytes=0, accepted_r2_baseline_sha256=production.sha(source), supplemental_literal_changes=5)
        if production.sha(ROOT / item['file']) != item['target_sha256']:
            raise ValueError('Combined literal outputs differ from manifest')
    production.write_json(PROPOSALS, merged)
    if production.read_json(PROPOSALS) != merged:
        raise ValueError('Combined proposal readback differs')
    production.write_json(ROOT / 'supplement_validation.json', {'status': 'PASS', 'supplemental_literal_changes': 5, 'total_audited_translated_literals': 54, 'instruction_or_function_metadata_changes': 0, 'new_required_font_characters': [], 'proposals': str(PROPOSALS), 'proposals_sha256': production.sha(PROPOSALS), 'runtime_tested': False})
    print(json.dumps({'status': 'PASS', 'records': 54, 'new_required_characters': [], 'proposals': str(PROPOSALS), 'output': str(ROOT)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
