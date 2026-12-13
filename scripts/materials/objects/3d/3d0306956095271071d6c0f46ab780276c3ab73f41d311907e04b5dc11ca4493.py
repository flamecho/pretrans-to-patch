import _ptp_source_config_c2377310ae as _ptp_config
import collections
import json
import re
import sqlite3
from project import *
ALIGN_TERMS = _ptp_config.value('align_terms_73e7c6f9ca')

def clean_direct(text):
    for old, new in ALIGN_TERMS.items():
        text = text.replace(old, new)
    return text

def normalized(text):
    return ''.join(re.sub('<br\\s*/?>', '', text, flags=re.I).split())

def main():
    records = json.loads((WORK / 'managedui_table_records.json').read_text('utf-8'))
    indices = json.loads((WORK / 'managedui_bonus_sources.json').read_text('utf-8'))
    tsv = {}
    for path in (WORK / 'managedui_bonus_0000.tsv', WORK / 'managedui_bonus_0466.tsv', WORK / 'managedui_bonus_0951.tsv'):
        for line in path.read_text('utf-8-sig').splitlines():
            if not line.strip():
                continue
            number, target = line.split('\t', 1)
            number = int(number)
            assert number not in tsv
            tsv[number] = clean_direct(target)
    assert set(tsv) == set(range(1401)), sorted(set(range(1401)) - set(tsv))
    direct = {entry['source']: tsv[entry['index']] for entry in indices}
    plan = []
    for record in records:
        if record['table'].endswith('.tips'):
            continue
        entry = dict(record)
        if 'target' not in entry:
            entry['target'] = direct[entry['source']]
            entry['provenance'] = 'direct_model_supplement_no_external_api'
        entry.pop('ambiguous', None)
        entry['wording_frozen'] = True
        plan.append(entry)
    plan += json.loads((WORK / 'managedui_af_plan.json').read_text('utf-8'))
    plan += json.loads((WORK / 'managedui_native_plan.json').read_text('utf-8'))
    glossary = WORK / 'managedui_glossary_plan.json'
    if glossary.exists():
        plan += json.loads(glossary.read_text('utf-8'))
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        donors = {source: (i, json.loads(t)['rengong']) for i, source, t in db.execute('SELECT id,source,machineTrans FROM artificialtrans')}
    for entry in plan:
        if entry.get('provenance', '').startswith('direct_model') and entry['source'] in donors:
            donor_id, donor_target = donors[entry['source']]
            if re.search('[ぁ-ヺ]', donor_target) is None and '�' not in donor_target:
                entry['target'] = donor_target
                entry['db_id'] = donor_id
                entry['provenance'] = 'sqlite_exact_reviewed'
        entry.setdefault('source_op', 'ldstr')
    selectors = [(p['assembly'], p['method_token'], p['il_offset']) for p in plan]
    assert len(selectors) == len(set(selectors))
    types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    methods = {m['token']: m for t in types for m in t['methods']}
    for entry in plan:
        assert entry['target'] and '�' not in entry['target'], entry
        method = methods[entry['method_token']]
        instructions = method['instructions'] or []
        if isinstance(instructions, dict):
            instructions = [instructions]
        instruction = next((i for i in instructions if i['offset'] == entry['il_offset']))
        assert instruction['op'] == entry['source_op'], (entry, instruction)
        assert instruction['operand'] == entry.get('source_operand', entry['source']), (entry, instruction)
        entry['source_br'] = entry['source'].count('<br>')
        entry['target_br'] = entry['target'].count('<br>')
        assert sorted(re.findall('%\\w+%', entry['source'])) == sorted(re.findall('%\\w+%', entry['target'])), entry
    save(WORK / 'managed_translation_plan.json', plan)
    summary = {'fields': len(plan), 'glossary_included': glossary.exists(), 'provenance': dict(collections.Counter((e['provenance'] for e in plan))), 'tables': dict(collections.Counter((e.get('table', 'native_ui') for e in plan))), 'selectors_verified': len(plan), 'notes': ['Wording frozen; primary applies native-consumer soft wrapping separately.', '4 live default name initializers are ldsfld Empty to ldstr 千寻; existing saves override defaults.']}
    save(WORK / 'managedui_plan_summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    log(f'内嵌界面译文已合并{len(plan)}个精确IL字段，全部原指令与原值断言通过；包含默认姓名初值及系统提示。辞典合并状态：{glossary.exists()}，排版将由最终原生消费宽度统一处理。')
if __name__ == '__main__':
    main()
