"""Merge immutable donor/supplement wording, with explicit repair provenance."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import collections
import re
from project import ROOT, load, save, log
from build_translation_audit import norm
MACRO = re.compile('%family%%name%|%name%|%family%')
NAME_REPAIRS = {22232: '至于%name%，%name%和你们之间的事，她又老想瞒着我……！', 26460: '像这样，有这么多人说喜欢%name%，就说明你真的是个很棒的人啊。', 51833: '我向%name%的妈妈打听了%name%喜欢吃的菜，然后准备好了。'}
SOURCE_REPAIRS = _ptp_config.value('source_repairs_08c0de9469')

def main():
    todo = {x['id']: x for x in load(ROOT / 'extract/missing_translation_candidates.json')}
    supplements = {}
    for fn in ('reused_candidates.json', 'unchanged_identifiers.json'):
        for row in load(ROOT / 'translation' / fn):
            assert row['id'] not in supplements
            supplements[row['id']] = row
    for path in sorted((ROOT / 'translation').glob('direct_*.tsv')):
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            number, target = line.split('\t', 1)
            number = int(number)
            assert number not in supplements, (path, number)
            supplements[number] = {**todo[number], 'target': target, 'provenance': 'current_model_direct_translation_no_external_api', 'ledger': path.name}
    assert set(supplements) == set(todo)
    by_source = {x['source']: x for x in supplements.values()}
    repairs = {x['database_row_id']: x for x in load(ROOT / 'db/translation_repairs.json')}
    records = [__import__('json').loads(line) for line in (ROOT / 'extract/translation_records_native_fixed.jsonl').read_text(encoding='utf-8').splitlines()]
    context_repairs = {}
    for line in (ROOT / 'translation/context_repairs.tsv').read_text(encoding='utf-8-sig').splitlines():
        if line.strip():
            record_id, translation = line.split('\t', 1)
            source_key = norm(records[int(record_id)]['source'])
            assert source_key not in context_repairs
            context_repairs[source_key] = translation
    pending, frozen, repair_ledger = ([], [], [])
    for number, record in enumerate(records):
        source = record['source']
        donor = record.get('donor')
        provenance = []
        if donor:
            target = donor['translation']
            provenance.append('supplied_sqlite_machineTrans.rengong_machine_translation_unproofread')
            if donor['db_id'] in repairs:
                repair = repairs[donor['db_id']]
                assert target == repair['database_translation']
                target = repair['corrected_translation']
                provenance.append('direct_repair_corrupt_replacement_characters')
            if donor['db_id'] in NAME_REPAIRS:
                target = NAME_REPAIRS[donor['db_id']]
                provenance.append('direct_repair_dynamic_name_multiplicity')
            macros = MACRO.findall(source)
            if macros and (not MACRO.search(target)):
                occurrences = target.count('千寻')
                if occurrences == len(macros):
                    for macro in macros:
                        target = target.replace('千寻', macro, 1)
                    provenance.append('restored_original_dynamic_macro_sequence')
                else:
                    pending.append({'record': number, 'reason': 'name_surrogate_count', 'source': source, 'target': target, 'macros': macros})
        elif record.get('native_nameplate_identity'):
            target = source
            provenance.append('native_dynamic_nameplate_identity_no_fixed_name')
        else:
            row = by_source[record.get('supplement_source', source)]
            target = row['target']
            provenance.append(row['provenance'])
        if record.get('inline_nameplate_removed_from_body'):
            prefix = next((prefix for prefix in ('＠千寻 ', '＠%name% ') if target.startswith(prefix)), None)
            assert prefix is not None
            target = target[len(prefix):]
            provenance.append('native_reader_correction_nameplate_is_separate_field')
        if source in SOURCE_REPAIRS:
            target = SOURCE_REPAIRS[source]
            provenance.append('direct_semantic_clause_alignment_for_original_timed_waits')
        if norm(source) in context_repairs:
            target = context_repairs[norm(source)]
            provenance.append('direct_context_review_of_incomplete_or_mistranslated_donor')
        if '五次元ポケット' in source and '四次元口袋' in target:
            target = target.replace(_ptp_config.value('original_text_c493814aef'), _ptp_config.value('replacement_text_4d5e6ee893'))
            provenance.append('source_confirmed_five_dimensional_pocket')
        if 'ホンジャタウン' in source and '本嘉城' in target:
            target = target.replace('本嘉城', '本佳镇')
            provenance.append('series_terminology_consistency')
        if 'マルッチー' in source:
            revised = target.replace('玛尔奇', '丸奇').replace('丸琪', '丸奇')
            if revised != target:
                target = revised
                provenance.append('source_confirmed_mascot_name_consistency')
        if norm(source) == norm('Ｙｏｕ\u3000ｍａｋｅ\u3000ｍｅ\u3000ｓｏ\u3000ｈａｐｐｙｂｅｉｎｇ\u3000ａｒｏｕｎｄ\u3000ａｌｌ\u3000ｔｈｅ\u3000ｔｉｍｅ．'):
            target = '一直有你陪在身边，让我无比幸福。'
            provenance.append('direct_translation_of_untranslated_english_sentence')
        if 'イエス' in source:
            revised = target.replace('伊耶斯', '伊耶须').replace('耶斯', '伊耶须')
            if revised != target:
                provenance.append('source_confirmed_character_name_spelling')
                target = revised
        if record['kind'].startswith('managed:'):
            target = target.replace('<br>', '')
        target = target.replace('\r', '').replace('\n', '')
        if MACRO.findall(source) != MACRO.findall(target):
            pending.append({'record': number, 'reason': 'macro_sequence', 'source': source, 'target': target})
        if '�' in target:
            pending.append({'record': number, 'reason': 'replacement_character', 'source': source, 'target': target})
        if record['kind'] == 'managed:dictionary' and (not re.match('^【[^】]+】.+$', target)):
            pending.append({'record': number, 'reason': 'dictionary_structure', 'source': source, 'target': target})
        frozen.append({**record, 'record': record.get('stable_record', number), 'target': target, 'provenance': provenance, 'wording_frozen': True})
        if len(provenance) > 1:
            repair_ledger.append({'record': number, 'source': source, 'target': target, 'db_id': donor['db_id'] if donor else None, 'provenance': provenance})
    save(ROOT / 'translation/supplements_merged.json', list(supplements.values()))
    save(ROOT / 'translation/frozen_pending.json', pending)
    save(ROOT / 'translation/frozen_repairs.json', repair_ledger)
    path = ROOT / 'translation/frozen_records.jsonl'
    path.write_text(''.join((__import__('json').dumps(x, ensure_ascii=False) + '\n' for x in frozen)), encoding='utf-8')
    print('records', len(frozen), 'pending', len(pending), 'kinds', dict(collections.Counter((x['kind'] for x in frozen))))
    for row in pending[:30]:
        print(row)
    log(f'合并{len(frozen)}条显示记录与2199项独立缺项台账；姓名宏、损坏字符、辞典结构初检待处理{len(pending)}项。译库来源按机翻未校对记录，未将rengong字段误称人工翻译。')
if __name__ == '__main__':
    main()
