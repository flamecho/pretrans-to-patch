"""Match only typed, visible CSV fields; preserve numeric and resource keys."""
from pathlib import Path
from collections import defaultdict, Counter
import json
import sqlite3
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress

def norm(text):
    return re.sub('[\\s\\u3000]', '', text)

def main():
    con = sqlite3.connect(next((WORK / 'donor').glob('*.sqlite')).as_uri() + '?mode=ro', uri=True)
    donor = defaultdict(list)
    for row_id, source, raw in con.execute('select id,source,machineTrans from artificialtrans'):
        target = json.loads(raw or '{}').get('rengong')
        if isinstance(target, str) and target.strip():
            donor[norm(source)].append({'id': row_id, 'source': source, 'translation': target})
    tables = json.loads((REPORT / 'csv-tables-original.json').read_text('utf8'))
    entries = []
    for table in tables:
        for index, row in enumerate(table['rows']):
            member = table['member']
            fields = range(len(row)) if member == 'extra/item.csv' else [4] if member == 'extra/scene.csv' else [0] if member == 'extra/special.csv' and index == 2 else []
            for field in fields:
                text = row[field]
                candidates = donor.get(norm(text), [])
                unique = {value['translation'] for value in candidates}
                entries.append({'selector': f'{member}:{index}:{field}', 'member': member, 'row': index, 'field': field, 'source': text, 'candidates': candidates, 'status': 'candidate' if len(unique) == 1 else 'missing' if not unique else 'ambiguous'})
    save(REPORT / 'auxiliary-csv-candidates.json', entries)
    print('COUNTS', dict(Counter((row['status'] for row in entries))))
    for row in entries:
        if row['status'] != 'candidate':
            print(row['selector'], json.dumps(row['source'], ensure_ascii=False))
if __name__ == '__main__':
    main()
