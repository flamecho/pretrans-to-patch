from __future__ import annotations
import collections
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
import UnityPy
TAG_RE = re.compile('</?[A-Za-z_][A-Za-z0-9_]*(?:"[^"]*"|[^>"])*?/?>')
ATTR_RE = re.compile('([A-Za-z_][A-Za-z0-9_]*)\\s*=\\s*"([^"]*)"')
MACROS = re.compile('%family%%name%|%name%|%family%')
VISIBLE_ATTRIBUTES = {('case', 'value'), ('place', 'name'), ('mobilephone', 'title'), ('mobilephone', 'from'), ('ruby', 'value')}

def norm(text):
    return ''.join((c for c in unicodedata.normalize('NFKC', text) if not c.isspace()))

def donor_key(text):
    return norm(MACROS.sub('チヒロ', text))

def main():
    lookup = {}
    with sqlite3.connect(str(ROOT / 'db/TOKYOヤマノテBOYS for V FAN DISC.sqlite')) as db:
        for row_id, source, raw in db.execute('select id,source,machineTrans from artificialtrans'):
            target = json.loads(raw)['rengong']
            key = norm(source)
            assert key not in lookup
            lookup[key] = {'db_id': row_id, 'source': source, 'translation': target}
    env = UnityPy.load(str(ROOT / 'extract/cache/psarc/Media/resources.assets'))
    records = []
    scripts = []
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        ta = obj.read()
        raw = ta.m_Script if isinstance(ta.m_Script, bytes) else ta.m_Script.encode('utf-8', 'surrogateescape')
        if not raw.startswith(b'\xff\xfe'):
            continue
        text = raw[2:].decode('utf-16-le')
        scripts.append({'id': obj.path_id, 'name': ta.m_Name, 'length': len(text), 'crlf': text.count('\r\n'), 'lf': text.count('\n'), 'cr': text.count('\r')})
        spans, offset = ([], 0)

        def add(kind, source, spanlist):
            if not source.strip():
                return
            item = {'asset_id': obj.path_id, 'asset_name': ta.m_Name, 'kind': kind, 'source': source, 'spans': spanlist}
            donor = lookup.get(donor_key(source))
            if donor:
                item['donor'] = donor
            records.append(item)

        def flush():
            if spans:
                add('body', ''.join((text[a:b] for a, b in spans)), spans.copy())
                spans.clear()
        for full_line in text.splitlines(keepends=True):
            line = full_line.rstrip('\r\n')
            native_line = line.split('//', 1)[0]
            if native_line.lstrip(' \t').startswith('＠'):
                start = offset + native_line.index('＠') + 1
                add('nameplate', text[start:offset + len(native_line)].strip(), [[start, offset + len(native_line)]])
                offset += len(full_line)
                continue
            pos = 0
            for match in TAG_RE.finditer(native_line):
                if native_line[pos:match.start()].strip():
                    spans.append([offset + pos, offset + match.start()])
                token = match.group()
                tag = re.match('</?([\\w]+)', token).group(1)
                attrs = dict(ATTR_RE.findall(token))
                closing = token.startswith('</')
                if tag == 'pb' or (tag == 'wait' and 'key' in attrs) or (tag == 'select' and (not closing)) or (tag == 'place' and (not closing)):
                    flush()
                for attr in ATTR_RE.finditer(token):
                    if (tag, attr.group(1)) in VISIBLE_ATTRIBUTES:
                        a, b = (offset + match.start() + attr.start(2), offset + match.start() + attr.end(2))
                        add(f'attribute:{tag}.{attr.group(1)}', attr.group(2), [[a, b]])
                pos = match.end()
            if native_line[pos:].strip():
                spans.append([offset + pos, offset + len(native_line)])
            offset += len(full_line)
        flush()
        assert offset == len(text)
    tables = json.loads((ROOT / 'extract/managed_tables.json').read_text(encoding='utf-8'))
    allowed = {'title', 'description', 'explain', 'word'}
    for table in tables:
        active = table['owner'].startswith(('Sqt.ALL.', 'Sqt.BV.', 'Sqt.FG.', 'Sqt.PR.', 'Sqt.AF.'))
        if not active:
            continue
        for n, row in enumerate(table['rows']):
            if table['owner'].endswith('.tips'):
                source = '【' + row['word']['value'] + '】' + row['explain']['value'].replace('<br>', '').replace('｢', '「').replace('｣', '」')
                record = {'kind': 'managed:dictionary', 'owner': table['owner'], 'row': n, 'source': source, 'word': row['word'], 'explain': row['explain'], 'kana': row['kana'], 'id': row['variablename']['value']}
                donor = lookup.get(donor_key(source))
                if donor:
                    record['donor'] = donor
                records.append(record)
                continue
            for column in table['columns']:
                value = row[column]['value']
                if column not in allowed or not isinstance(value, str) or (not value.strip()):
                    continue
                record = {'kind': f'managed:{column}', 'owner': table['owner'], 'row': n, 'source': value, 'site': row[column]['site']}
                donor = lookup.get(donor_key(value.replace('<br>', '')))
                if donor:
                    record['donor'] = donor
                records.append(record)
    (ROOT / 'extract/translation_records.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in records)), encoding='utf-8')
    missing = collections.defaultdict(list)
    for n, record in enumerate(records):
        if 'donor' not in record:
            missing[record['source']].append(n)
    todo = [{'id': n + 1, 'source': source, 'record_indexes': indexes, 'kinds': sorted({records[i]['kind'] for i in indexes})} for n, (source, indexes) in enumerate(missing.items())]
    (ROOT / 'extract/missing_translation_candidates.json').write_text(json.dumps(todo, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = {'scripts': scripts, 'records': len(records), 'by_kind': dict(collections.Counter((r['kind'] for r in records))), 'matched_by_kind': dict(collections.Counter((r['kind'] for r in records if 'donor' in r))), 'unmatched_unique': len(todo), 'unmatched_records': sum((len(x['record_indexes']) for x in todo))}
    (ROOT / 'extract/translation_match_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print({k: v for k, v in summary.items() if k != 'scripts'})
    print('Newline variants', collections.Counter((s['crlf'] == s['lf'] == s['cr'] for s in scripts)))
    print('Unmatched samples', [(x['id'], x['source'][:100], x['kinds']) for x in todo[:15]])
if __name__ == '__main__':
    main()
