import collections
import json
import re
import sqlite3
from project import *

def norm(text):
    return ''.join(re.sub('<br\\s*/?>', '', text, flags=re.I).split())

def main():
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        donors = [{'id': row[0], 'source': row[1], 'target': json.loads(row[2])['rengong']} for row in db.execute('SELECT id,source,machineTrans FROM artificialtrans')]
    exact = {r['source']: r for r in donors}
    normalized = collections.defaultdict(list)
    for donor in donors:
        normalized[norm(donor['source'])].append(donor)
    tables = json.loads((WORK / 'sqt_tables.json').read_text('utf-8'))
    records = []
    selected = {'tips': ['word', 'explain'], 'special_subscenario_item': ['title', 'description'], 'special_voice_vol': ['description']}
    for table in tables:
        if not re.match('^Sqt\\.(HM|SM|DC|EVE)\\.', table['type']):
            continue
        suffix = table['type'].rsplit('.', 1)[-1]
        for row_index, row in enumerate(table['rows']):
            for column in selected.get(suffix, []):
                field = row[column]
                if not isinstance(field, dict) or not field.get('value'):
                    continue
                source = field['value']
                record = dict(assembly='Assembly-CSharp.dll', method_token=field['method_token'], il_offset=field['il_offset'], source=source, table=table['type'], column=column, row=row_index, id=f"{field['method_token']:08x}:{field['il_offset']:x}")
                match = exact.get(source)
                kind = 'sqlite_exact'
                if match is None:
                    candidates = normalized.get(norm(source), [])
                    if candidates and len({norm(x['target']) for x in candidates}) == 1:
                        match, kind = (candidates[0], 'sqlite_whitespace_br_normalized')
                    elif candidates:
                        record['ambiguous'] = candidates
                if match:
                    record.update(target=match['target'], provenance=kind, db_id=match['id'])
                records.append(record)
    save(WORK / 'managedui_table_records.json', records)
    missing = {}
    for record in records:
        if 'target' not in record:
            missing.setdefault(record['source'], []).append(record['id'])
    save(WORK / 'managedui_table_missing.json', [{'source': text, 'ids': ids} for text, ids in missing.items()])
    print(collections.Counter(((r['table'].rsplit('.', 1)[-1], 'matched' if 'target' in r else 'missing') for r in records)))
    print('records', len(records), 'missing unique', len(missing))
    for index, (source, ids) in enumerate(missing.items()):
        print(index, source.replace('<br>', '\\n'))
if __name__ == '__main__':
    main()
