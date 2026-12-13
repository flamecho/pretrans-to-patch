"""Freeze reviewed wording separately from the subsequent wrap-only pass."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
import re
from project import *
from inspect_fonts import adapter
from supplement_text import direct_translation, debug_option, MANUAL

def main():
    native = (WORK / 'original/main.flat').read_bytes()
    selected = []
    excluded = []
    unresolved = []
    for row in load(WORK / 'native-review-plan.json'):
        source = row['source']
        if row['category'] != 'text display candidate' or len(source) == 1:
            excluded.append({**row, 'decision': 'preserve name-entry character catalogue, native binary data, or diagnostic'})
            continue
        if source.startswith('、。，．・？！'):
            excluded.append({**row, 'decision': 'preserve native kinsoku punctuation table'})
            continue
        if source in MANUAL and (not row['baseline_changed'] or re.search('[\\u3040-\\u30ff]', row['baseline'])):
            text = MANUAL[source]
            provenance = 'direct current assistant translation/correction; current-title context reviewed'
        elif row['baseline_changed']:
            text = row['baseline']
            provenance = row['provenance']
        elif row['proposed'] is not None:
            text = row['proposed']
            provenance = row['provenance']
            if source[:1] not in ('「', '『', '【') and len(text) > 1 and ((text[0], text[-1]) in [('「', '」'), ('【', '】')]):
                text = text[1:-1]
        else:
            text = direct_translation(source)
            provenance = 'direct current assistant translation; exact UI label/template and names reviewed'
        if text is None or re.search('[\\u3041-\\u3096\\u30a1-\\u30fa\\u30fc-\\u30ff]', text):
            unresolved.append({**row, 'proposed_direct': text})
            continue
        assert re.findall('%(?:%|\\d*\\$?[dsf])', source) == re.findall('%(?:%|\\d*\\$?[dsf])', text), (source, text)
        assert adapter.native_control_signature(source) == adapter.native_control_signature(text), (row['offset_hex'], source, text)
        owned = len(bytes.fromhex(row['raw_hex']))
        encoded = adapter.encode_native_bytes(text, {})
        selected.append({**row, 'translation': text, 'provenance': provenance, 'owned_bytes': owned, 'estimated_pua_bytes': len(encoded), 'fits_owned_slot': len(encoded) <= owned, 'new_translation': not row['baseline_changed']})
    save(WORK / 'supplement-native-draft.json', selected)
    save(WORK / 'native-excluded-carriers.json', excluded)
    save(WORK / 'native-direct-unresolved.json', unresolved)
    edits = []
    for row in load(WORK / 'script-unusual-fields.json'):
        assert row['script'] == 'PRG_NAME' and row['opcode'] == '0x10c'
        text = row['source'].replace('幼少', '童年')
        edits.append({**row, 'translation': text, 'provenance': 'direct current assistant; formatted dynamic name retained'})
    for row in load(WORK / 'script-visible-unmodified.json'):
        if row['script'] != 'DEBUG':
            continue
        assert row['opcode'] == '0x5c'
        label, comma, branch = row['source'].rpartition(',')
        assert comma
        text = debug_option(label) + comma + branch
        assert not re.search('[\\u3040-\\u30ff]', text), text
        edits.append({**row, 'translation': text, 'provenance': 'direct current assistant; AUTOEXEC references DEBUG; branch suffix byte-preserved'})
    with (WORK / 'text_inventory.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['script'] == 'DEBUG' and row['opcode'] == '0xfd' and (row['source'] == 'めぐみ'):
                edits.append({**row, 'translation': '惠', 'provenance': 'default given name consistent with existing normal-game initialization'})
    save(WORK / 'supplement-script-frozen.json', edits)
    over = [r for r in selected if not r['fits_owned_slot']]
    save(WORK / 'native-owned-slot-overflows.json', over)
    if not unresolved and (not over):
        save(WORK / 'supplement-native-frozen.json', selected)
        progress(f"补译文字已冻结：原生文字{len(selected)}条，其中新增{sum((r['new_translation'] for r in selected))}条；脚本补齐{len(edits)}处动态名札、调试选项和默认名。全部原生译文均在各自槽位内，未调用其他翻译API。")
    save(REPORT / '新增补译用语台账_草案.json', {'native': selected, 'script': edits, 'external_translation_api_used': False, 'unresolved_count': len(unresolved), 'database_notice': 'The supplied database declares unproofread machine translation; rengong does not prove human proofreading.', 'CERO': 'Preserved rating-review excerpt script, self-identified by first messages; no script or native literal entry reference found. Not a normal-game screen.', 'runtime_tested': False})
    print('NATIVE', len(selected), 'NEW', sum((r['new_translation'] for r in selected)), 'SCRIPT', len(edits), 'UNRESOLVED', len(unresolved), 'OVERSIZE', len(over))
    for row in unresolved:
        print('UNRESOLVED', row['offset_hex'], repr(row['source']), '=>', repr(row.get('proposed_direct')))
    for row in over:
        print('OVERSIZE', row['offset_hex'], row['owned_bytes'], row['estimated_pua_bytes'], repr(row['source']), '=>', repr(row['translation']))
if __name__ == '__main__':
    main()
