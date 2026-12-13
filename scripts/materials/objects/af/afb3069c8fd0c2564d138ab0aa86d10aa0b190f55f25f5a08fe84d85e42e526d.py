"""Inspect exact shared consumers and native string-reference edit feasibility."""
from collections import defaultdict, Counter
import hashlib
import json
import re
import struct
import sys
from project import WORK, DURABLE, log, save
sys.path[:0] = [str(WORK / 'diagnostic_deps'), str(WORK / 'diagnostic_aot_v67_20261205')]
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

def main():
    root = WORK / 'diagnostic_aot_v67_20261205'
    out = WORK / 'revision_ui_outline_20261205'
    rows = json.loads((root / 'remaining_consumer_classification.json').read_text('utf-8'))
    brief = [{'source': r['source'], 'targets': r['targets'], 'unscoped': [x['method'] for x in r['unscoped_consumers']], 'extra': {k: v for k, v in r.items() if k not in ['source', 'targets', 'consumers', 'unscoped_consumers', 'planned_fields', 'original_allocation_bytes', 'target_encoded_bytes', 'us_index', 'reasons']}} for r in rows]
    save(out / 'shared_slot_brief.json', brief)
    assemblies = [json.loads((WORK / 'managed_full' / a).read_text('utf-8-sig')) for a in ['Assembly-CSharp.dll.json', 'Assembly-CSharp-firstpass.dll.json']]
    types = {t['type']: t for t in assemblies[0]}
    legacy = [name for name in types if name.startswith('Sqt.') and name.count('.') == 1 and ('tips' in name.lower())]
    refs = []
    for ai, assembly in enumerate(assemblies):
        for typ in assembly:
            for m in typ['methods']:
                instructions = m['instructions'] or []
                instructions = [instructions] if isinstance(instructions, dict) else instructions
                for ins in instructions:
                    operand = str(ins['operand'] or '')
                    for name in legacy:
                        if name + '::' in operand and typ['type'] != name:
                            refs.append({'assembly': ai, 'caller_type': typ['type'], 'caller': m['signature'], 'op': ins['op'], 'operand': operand, 'legacy': name})
    save(out / 'legacy_tips_static_references.json', {'legacy_types': legacy, 'references': refs})
    methods = [m for name in legacy + ['Sqt.DC.tips', 'Sqt.EVE.tips', 'Sqt.HM.tips', 'Sqt.SM.tips'] for m in types.get(name, {}).get('methods', []) if m['name'] == '.cctor']
    raw = (WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf').read_bytes()
    dis = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    listings = []
    for m in methods:
        rid = (m['token'] & 16777215) - 1
        a, b = struct.unpack_from('<II', raw, 8415632 + rid * 4)
        start, end = (358192 + a, 358192 + b)
        va = 2164260864 + start - 224
        listings.append({'method': m['signature'], 'token': m['token'], 'file_offset': start, 'va': va, 'bytes': end - start, 'first_native': [f'{i.address:08x} {i.bytes.hex():10s} {i.mnemonic} {i.op_str}' for i in dis.disasm(raw[start:min(end, start + 1200)], va)]})
    save(out / 'tips_cctor_reference_patterns.json', listings)
    inventory = json.loads((WORK / 'source_ldstr_token_inventory.json').read_text('utf-8-sig'))
    got = json.loads((root / 'actual_v67_got_records.json').read_text('utf-8'))
    byus = defaultdict(list)
    for r in inventory:
        byus[r['us_index']].append(r)
    private = []
    for r in got:
        if r['first_values'][:2] != [17, 0]:
            continue
        us = r['first_values'][2]
        uses = byus.get(us, [])
        if uses and all((any((u['method'].startswith('System.Void ' + name + '::') for name in legacy)) for u in uses)):
            private.append({'got_slot': r['got_slot'], 'us_index': us, 'source': uses[0]['text'], 'got_file_offset': r['file_offset'], 'consumers': uses})
    save(out / 'legacy_tips_private_string_slots.json', private)
    safe = json.loads((root / 'safe_slot_ledger.json').read_text('utf-8'))
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    pi = {r.get('id', str(r['method_token']) + ':' + str(r['il_offset'])): r for r in plan}
    groups = defaultdict(list)
    for r in safe:
        groups[r['target'].replace('<br>', '')].append(r)
    duplicates = [rs for rs in groups.values() if len(rs) > 1 and all((pi.get(i, {}).get('table', '').endswith('.tips') for r in rs for i in r['planned_fields']))]
    summary = {'legacy_types': legacy, 'external_static_references': len(refs), 'private_legacy_got_slots': len(private), 'tips_flattened_equal_groups': len(duplicates), 'tips_flattened_equal_spare_slots': sum((len(rs) - 1 for rs in duplicates)), 'duplicate_groups': [{'target': rs[0]['target'], 'us_indices': [r['us_index'] for r in rs]} for rs in duplicates], 'runtime_tested': False, 'installed_files_changed': False}
    save(out / 'remaining_glossary_native_feasibility.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps([{'source': r['source'], 'targets': r['targets'], 'unscoped': r['unscoped']} for r in brief], ensure_ascii=False, indent=2))
    for r in listings:
        if 'Sqt.DC.tips::' in r['method']:
            print('\n'.join(r['first_native'][:135]))
    log(f'共享辞典核对：原生旧版tips类{legacy}，两程序集静态外部字段引用{len(refs)}处、独占LDSTR槽{len(private)}个；当前四tips初始化中存在重复GOT初始化项。仍只做数据引用可行性分析，未改安装。')
if __name__ == '__main__':
    main()
