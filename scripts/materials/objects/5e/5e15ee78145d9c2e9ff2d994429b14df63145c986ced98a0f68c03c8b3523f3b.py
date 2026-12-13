"""Assemble authored translations; preserve input repertoire and formatting tokens."""
import _ptp_source_config_2e42e111e8 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
HERE = Path(__file__).resolve().parent
GLOSSARY_REVISIONS = _ptp_config.value('glossary_revisions_24e34073d2')

def tokens(text):
    return re.findall('#[A-Za-z]+\\[[^\\]]*\\]|%(?:[-+0 #]*\\d*(?:\\.\\d+)?)?[dsuf]|%%', text)

def main():
    queue = json.loads((HERE / 'reports/table_manual_queue.json').read_text('utf-8'))
    authored = {}
    for path in sorted(HERE.glob('manual_tables_*.tsv')):
        for line in path.read_text('utf-8').splitlines():
            if not line:
                continue
            key, target = line.split('\t', 1)
            index = int(key)
            assert index not in authored, (index, path)
            for old, new in GLOSSARY_REVISIONS.items():
                target = target.replace(old, new)
            authored[index] = target
    preserved = []
    source_map = {}
    for row in queue:
        identifier = row['id']
        selector = row['selectors'][0]
        if identifier not in authored:
            assert selector['file'] == 'script/10' and (27 <= selector['row'] <= 37 or 39 <= selector['row'] <= 87)
            authored[identifier] = row['source']
            preserved.append({'id': identifier, 'source': row['source'], 'reason': 'Native selectable kana/Latin/digit/symbol input repertoire; preserve characters and their order'})
        target = authored[identifier]
        assert tokens(target) == tokens(row['source']), (identifier, tokens(row['source']), tokens(target))
        source_map[row['source']] = {'translation': target, 'origin': 'preserved.input_repertoire' if any((v['id'] == identifier for v in preserved)) else 'model.direct.contextual', 'manual_queue_id': identifier}
    assert len(authored) == len(queue)
    rows = json.loads((HERE / 'reports/extended_table_candidates.json').read_text('utf-8'))
    for row in rows:
        if row['translation'] is None:
            value = source_map[row['source']]
            row['translation'] = value['translation']
            row['translation_source'] = value['origin']
            row['manual_queue_id'] = value['manual_queue_id']
        else:
            row['translation_source'] = row['candidate_match']
        if row['file'] == 'script/10' and row['row'] in (1, 2):
            row['translation'] = {1: '是', 2: '否'}[row['row']]
            row['translation_source'] = 'model.contextual_yes_no_confirmation'
        assert tokens(row['translation']) == tokens(row['source']), (row['file'], row['row'])
    (HERE / 'reports/table_translations_authored.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'reports/preserved_input_repertoire.json').write_text(json.dumps(preserved, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'table_fields': len(rows), 'unique_manual_queue': len(queue), 'preserved_repertoire_groups': len(preserved), 'authored_or_contextual_fields': sum((row['translation'] != row['source'] for row in rows)), 'status': 'AUTHORED_NOT_YET_LAYOUT_FROZEN'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
