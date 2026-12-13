"""Offset-preserving discovery of the title's LTE display fields."""
from collections import Counter, defaultdict
import hashlib
import json
import re
import sqlite3
from project import *
TAG = re.compile('</?([A-Za-z_][A-Za-z_0-9]*)(?:"[^"]*"|[^>"\\\']|\\\'[^\\\']*\\\')*?/?>')
ATTR = re.compile('([A-Za-z_][A-Za-z_0-9]*)\\s*=\\s*"([^"]*)"')
PREFIXES = ('TYB_', 'TYBV_', 'TYBPSP_', 'book_', 'ifdata_')
REMNANT = re.compile('^[\\s"]*(?:[A-Za-z_][A-Za-z_0-9]*\\s*=\\s*"[^"]*"\\s*)*>*[\\s"]*$')

def trim_comment(line):
    pos = 0
    while pos < len(line):
        if line.startswith('//', pos):
            return line[:pos]
        if line[pos] == '<':
            match = TAG.match(line, pos)
            if match:
                pos = match.end()
                continue
        pos += 1
    return line

def norm(text):
    return ''.join(text.replace('%name%', 'チヒロ').split())

def parse(row):
    raw = Path(row['path']).read_text('utf-8')
    output = []
    buffer = []
    speaker = ''
    text_type = 'dialogue'
    page = 0

    def flush(boundary):
        nonlocal page
        if buffer:
            body = ''.join((item['text'] for item in buffer))
            if body.strip():
                output.append({'role': 'body', 'source': body, 'spans': list(buffer), 'speaker': speaker, 'text_type': text_type, 'boundary': boundary, 'page_index': page})
        buffer.clear()
        page += 1
    offset = 0
    for raw_line in raw.splitlines(keepends=True):
        line = trim_comment(raw_line.rstrip('\r\n'))
        if not line.strip():
            offset += len(raw_line)
            continue
        if line.lstrip().startswith(('＠', '@')):
            start = len(line) - len(line.lstrip()) + 1
            value = line[start:].strip()
            speaker = value
            if value:
                output.append({'role': 'speaker', 'source': value, 'spans': [{'start': offset + start, 'end': offset + start + len(value), 'text': value}], 'page_index': page})
            offset += len(raw_line)
            continue

        def add_plain(start, end):
            text = line[start:end]
            if not text.strip(' \t\u3000'):
                return
            if len(text) <= 64 and any((c in text for c in '<>="')) and REMNANT.fullmatch(text):
                return
            buffer.append({'start': offset + start, 'end': offset + end, 'text': text})
        cursor = 0
        for tag in TAG.finditer(line):
            add_plain(cursor, tag.start())
            name = tag.group(1).lower()
            closing = tag.group(0).startswith('</')
            attributes = {m.group(1): m.group(2) for m in ATTR.finditer(tag.group(0))}
            if name == 'pb' or (name == 'wait' and 'key' in attributes) or name == 'moshititle' or (name == 'select' and (not closing)):
                flush(name)
            if name == 'textboxtype':
                text_type = attributes.get('type', text_type)
            elif name == 'mobilephone':
                text_type = 'dialogue' if closing else 'mobilephone'
            fields = {'case': {'value'}, 'place': {'name'}, 'mobilephone': {'title', 'from'}, 'ruby': {'value'}}.get(name, set())
            for attr in ATTR.finditer(tag.group(0)):
                if attr.group(1) not in fields or not attr.group(2).strip():
                    continue
                if name == 'place':
                    flush('place')
                start, end = (offset + tag.start() + attr.start(2), offset + tag.start() + attr.end(2))
                output.append({'role': name + '@' + attr.group(1), 'source': attr.group(2), 'spans': [{'start': start, 'end': end, 'text': attr.group(2)}], 'page_index': page, 'text_type': text_type})
            cursor = tag.end()
        add_plain(cursor, len(line))
        offset += len(raw_line)
    flush('eof')
    for index, item in enumerate(output):
        item.update(id=f"{row['path_id']}:{index}", path_id=row['path_id'], script=row['name'])
        item['raw_range_sha256'] = hashlib.sha256(''.join((raw[s['start']:s['end']] for s in item['spans'])).encode('utf-8')).hexdigest()
        assert all((raw[s['start']:s['end']] == s['text'] for s in item['spans']))
    return output

def main():
    rows = json.loads((WORK / 'textasset_inventory.json').read_text('utf-8'))
    records = []
    included = []
    for row in rows:
        if row['carrier'] != 'script' or not row['name'].startswith(PREFIXES):
            continue
        included.append(row)
        records.extend(parse(row))
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        dbrows = [{'id': r[0], 'source': r[1], 'target': json.loads(r[2])['rengong']} for r in db.execute('SELECT id,source,machineTrans FROM artificialtrans')]
    exact = {r['source']: r for r in dbrows}
    normalized = defaultdict(list)
    for row in dbrows:
        normalized[norm(row['source'])].append(row)
    counts = Counter()
    missing = defaultdict(list)
    ambiguous = []
    for record in records:
        source = record['source'].replace('%name%', 'チヒロ')
        match = exact.get(source)
        kind = 'exact'
        if match is None:
            candidates = normalized.get(norm(source), [])
            if candidates and len({r['target'] for r in candidates}) == 1:
                match, kind = (candidates[0], 'whitespace_normalized')
            elif candidates:
                ambiguous.append({'record': record['id'], 'source': source, 'candidates': candidates})
        if match:
            record['db_id'] = match['id']
            record['match'] = kind
            record['candidate_translation'] = match['target']
        else:
            record['match'] = 'missing'
            missing[record['role'], record['source']].append(record['id'])
        counts[record['role'], record['match']] += 1
    save(WORK / 'visible_script_records.json', records)
    save(WORK / 'script_missing_records.json', [{'role': key[0], 'source': key[1], 'occurrences': ids} for key, ids in missing.items()])
    save(WORK / 'script_ambiguous_matches.json', ambiguous)
    stats = {'scripts': len(included), 'records': len(records), 'roles_and_match': [{'role': key[0], 'match': key[1], 'count': value} for key, value in counts.items()], 'missing_unique': len(missing), 'ambiguous_matches': len(ambiguous)}
    save(DURABLE / '剧本文字初步匹配.json', stats)
    log(f'按原生文本偏移完成{len(included)}份正式剧情/附加脚本的显示字段提取，共{len(records)}条正文、名札及上屏属性。初步缺失不同字段{len(missing)}项，已单独列出核对；所有源区间已逐条断言一致。')
    print(json.dumps(stats, ensure_ascii=False), flush=True)
    for role in sorted({key[0] for key in missing}):
        entries = [(key[1], len(ids)) for key, ids in missing.items() if key[0] == role]
        print(role, len(entries), json.dumps(entries[:12], ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
