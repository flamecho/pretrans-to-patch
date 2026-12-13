"""Classify deferred string consumers using extracted table-column evidence."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
sys.path.insert(0, str(WORK))
from project import log

def main():
    tables = json.loads((WORK / 'sqt_tables.json').read_text('utf8'))
    mapping = defaultdict(list)
    for table in tables:
        for index, row in enumerate(table['rows']):
            for column, value in row.items():
                if isinstance(value, dict) and 'method_token' in value and ('il_offset' in value):
                    mapping[value['method_token'], value['il_offset']].append({'table': table['type'], 'row': index, 'column': column, 'value': value['value']})
    deferred = json.loads((ROOT / 'native_long_strings_candidate/remaining_deferred_slot_ledger.json').read_text('utf8'))
    rows = []
    for row in deferred:
        result = dict(row)
        result['consumer_column_evidence'] = []
        for consumer in row['consumers']:
            values = mapping.get((consumer['method_token'], consumer['il_offset']), [])
            result['consumer_column_evidence'].append(dict(consumer, table_assignments=values, scoped=consumer not in row['unscoped_consumers']))
        if len(row['targets']) == 1 and row['targets'][0] == row['source']:
            result['disposition'] = 'no_text_change_required_all_consumers_already_equal_target'
        elif 'conflicting_frozen_targets' in row['reasons']:
            result['disposition'] = 'must_preserve_context_specific_targets'
        else:
            columns = [v for c in result['consumer_column_evidence'] if not c['scoped'] for v in c['table_assignments']]
            all_table = all((c['table_assignments'] for c in result['consumer_column_evidence'] if not c['scoped']))
            if all_table and all((v['column'] in ('title', 'voice_name') for v in columns)):
                result['disposition'] = 'candidate_same_visible_column_pending_actual_consumer_review'
            elif all_table:
                result['disposition'] = 'table_column_semantics_need_lookup_consumer_trace'
            else:
                result['disposition'] = 'native_behavior_or_display_consumer_needs_trace'
        rows.append(result)
    report = {'slots': len(rows), 'dispositions': dict(Counter((r['disposition'] for r in rows))), 'evidence': 'sqt_tables source method token and IL offset exact column assignments', 'native_changed': False}
    (ROOT / 'remaining_consumer_classification.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', 'utf8')
    (ROOT / 'remaining_consumer_classification_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf8')
    log('剩余49共享/冲突槽已按原表列赋值定位逐消费者分类，未一律判成内部键；下一步核对词条lookup列、地图显示字段及新增上下文原生路径，未安装新候选。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    for row in rows:
        assignments = [(v['table'], v['column']) for c in row['consumer_column_evidence'] if not c['scoped'] for v in c['table_assignments']]
        print(row['us_index'], row['source'], row['disposition'], assignments)
if __name__ == '__main__':
    main()
