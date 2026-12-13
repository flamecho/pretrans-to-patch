import collections
import importlib.util
import json
import re
import sqlite3
from pathlib import Path
ROOT = Path(__file__).parent
DEFAULTS = {'$f': 'ルシア', '$n': 'ルーシー', '$a': 'ほりックマ'}
ZH_DEFAULTS = {'$f': '露西亚', '$n': '露西', '$a': '霍利奇熊'}
RUBY = re.compile('｛[^／｝]*／([^｝]*)｝')

def key(text):
    return ''.join((character for character in text if not character.isspace()))

def clean(text):
    text = RUBY.sub('\\1', text.replace('@l', '').replace('`', ' '))
    for macro, value in DEFAULTS.items():
        text = text.replace(macro, value)
    return text.replace('\n', '').strip(' \t')

def main():
    records = json.loads((ROOT / 'visible_records.json').read_text(encoding='utf-8'))
    connection = sqlite3.connect(ROOT / 'translation_db/クロノスタシア.sqlite')
    database = collections.defaultdict(list)
    for identifier, source, value in connection.execute('select id,source,machineTrans from artificialtrans'):
        target = json.loads(value).get('rengong', '')
        assert target
        database[key(source)].append((identifier, source, target))
    speakers = collections.defaultdict(collections.Counter)
    current = ''
    current_file = ''
    for record in records:
        if record['file'] != current_file:
            current_file = record['file']
            current = ''
        if record['opcode'] == 78:
            current = record['text']
        elif record['opcode'] == 79:
            body = clean(record['text'])
            prefix = clean(current) if body.lstrip(' \t\u3000').startswith(('「', '（', '『')) else ''
            matches = database.get(key(prefix + body), [])
            if prefix and matches:
                target = matches[0][2]
                quote = re.search('[「（『“\\(]', target)
                if quote and quote.start() < 28:
                    speakers[current][target[:quote.start()].strip(' ：: ')] += 1
    name_map = {}
    for speaker, candidates in speakers.items():
        name_map[speaker] = candidates.most_common(1)[0][0]
    name_map.update(ZH_DEFAULTS)
    (ROOT / 'speaker_translation_candidates.json').write_text(json.dumps({speaker: dict(counts.most_common()) for speaker, counts in speakers.items()}, ensure_ascii=False, indent=2), encoding='utf-8')
    pending = []
    translated = []
    current = ''
    current_file = ''
    for record in records:
        if record['file'] != current_file:
            current_file = record['file']
            current = ''
        row = dict(record)
        source = record['text']
        if record['opcode'] == 78:
            current = source
            target = name_map.get(source)
            row['method'] = 'speaker_from_database'
        elif not source or source in ('◆シナリオタイトル◆', '回想'):
            target = source
            row['method'] = 'preserved_metadata_or_empty'
        else:
            body = clean(source)
            prefix = clean(current) if record['opcode'] == 79 and body.lstrip(' \t\u3000').startswith(('「', '（', '『')) else ''
            matches = database.get(key(prefix + body), [])
            if not matches:
                matches = database.get(key(body), [])
                prefix = ''
            if matches:
                assert len({match[2] for match in matches}) == 1
                identifier, db_source, target = matches[0]
                row['db_id'] = identifier
                row['method'] = 'db_exact' if db_source == prefix + body else 'db_whitespace'
                if prefix:
                    quote = re.search('[「（『“\\(]', target)
                    if quote and quote.start() < 28:
                        target = target[quote.start():]
                    else:
                        row['prefix_review'] = [prefix, target]
            else:
                target = None
                row['method'] = 'supplement_needed'
        row['target'] = target
        if target is None:
            pending.append(row)
        translated.append(row)
    for row in translated:
        if row['target'] is None or row['method'] == 'preserved_metadata_or_empty':
            continue
        target = row['target']
        for macro, chinese in ZH_DEFAULTS.items():
            count = row['text'].count(macro)
            if not count:
                continue
            if macro == '$f':
                target = target.replace('露西娅', chinese)
            if target.count(chinese) == count:
                target = target.replace(chinese, macro)
            elif target.count(macro) != count:
                row.setdefault('macro_review', []).append(macro)
        row['target'] = target
    (ROOT / 'translations_prepared.json').write_text(json.dumps(translated, ensure_ascii=False, indent=2), encoding='utf-8')
    unique = list(dict.fromkeys((row['text'] for row in pending)))
    (ROOT / 'supplements_needed.json').write_text(json.dumps(unique, ensure_ascii=False, indent=2), encoding='utf-8')
    macro = [row for row in translated if row.get('macro_review')]
    prefix = [row for row in translated if row.get('prefix_review')]
    (ROOT / 'translation_review.json').write_text(json.dumps({'macro': macro, 'prefix': prefix}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'rows': len(translated), 'methods': dict(collections.Counter((row['method'] for row in translated))), 'pending_unique': len(unique), 'macro_review': len(macro), 'prefix_review': len(prefix)}, ensure_ascii=False))
    print('SPEAKERS', json.dumps(name_map, ensure_ascii=False))
    print('MACRO EXAMPLES', json.dumps(macro[:15], ensure_ascii=False))
    print('PREFIX EXAMPLES', json.dumps(prefix[:12], ensure_ascii=False))
if __name__ == '__main__':
    main()
