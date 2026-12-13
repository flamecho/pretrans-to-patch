"""Audit body gaps before any script rewrite; no approximate tag relocation."""
from __future__ import annotations
import collections
import json
import re
from project import ROOT, load, save, log
from build_translation_audit import TAG_RE, ATTR_RE

def clean_comments(text):
    output = []
    for line in text.splitlines(keepends=True):
        cursor = 0
        while cursor < len(line):
            if line.startswith('//', cursor):
                line = line[:cursor] + ' ' * (len(line.rstrip('\r\n')) - cursor) + line[len(line.rstrip('\r\n')):]
                break
            if line[cursor] == '<':
                match = TAG_RE.match(line, cursor)
                if match:
                    cursor = match.end()
                    continue
            cursor += 1
        output.append(line)
    return ''.join(output)

def events_for(record, raw):
    events, position = ([], 0)
    for (a, b), (c, d) in zip(record['spans'], record['spans'][1:]):
        position += b - a
        gap = clean_comments(raw[b:c])
        remainder = TAG_RE.sub('', gap)
        if remainder.strip():
            events.append({'source_pos': position, 'tag': remainder, 'name': '__non_tag_gap__'})
        for match in TAG_RE.finditer(gap):
            tag = match.group()
            events.append({'source_pos': position, 'start': b + match.start(), 'end': b + match.end(), 'tag': tag, 'name': re.match('</?([\\w]+)', tag).group(1), 'closing': tag.startswith('</'), 'attributes': dict(ATTR_RE.findall(tag))})
    return events

def pairs_for(record, events):
    result, stacks = ([], collections.defaultdict(list))
    for i, event in enumerate(events):
        if event['name'] not in ('tips', 'color', 'ruby'):
            continue
        if event['closing']:
            opening = stacks[event['name']].pop() if stacks[event['name']] else None
            start = events[opening]['source_pos'] if opening is not None else 0
            result.append({'name': event['name'], 'start_event': opening, 'end_event': i, 'source_start': start, 'source_end': event['source_pos'], 'source': record['source'][start:event['source_pos']]})
        else:
            stacks[event['name']].append(i)
    for name, indexes in stacks.items():
        for opening in indexes:
            start = events[opening]['source_pos']
            result.append({'name': name, 'start_event': opening, 'end_event': None, 'source_start': start, 'source_end': len(record['source']), 'source': record['source'][start:]})
    return sorted(result, key=lambda x: (x['source_start'], -x['source_end']))

def main():
    inventory = {x['path_id']: x for x in load(ROOT / 'extract/textasset_inventory_by_id.json')}
    records = [json.loads(s) for s in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines()]
    raws = {}
    out, tags = ([], collections.Counter())
    terms = collections.defaultdict(list)
    for record in records:
        if record['kind'] != 'body':
            continue
        pid = record['asset_id']
        if pid not in raws:
            raws[pid] = Path(inventory[pid]['path']).read_bytes().decode('utf-8')
        raw = raws[pid]
        assert ''.join((raw[a:b] for a, b in record['spans'])) == record['source']
        events = events_for(record, raw)
        if events:
            pairs = pairs_for(record, events)
            row = {'record': record['record'], 'asset_id': pid, 'source': record['source'], 'target': record['target'], 'events': events, 'pairs': pairs}
            out.append(row)
            for pair in pairs:
                terms[pair['name'], pair['source']].append(record['record'])
            tags.update((x['name'] for x in events))
    save(ROOT / 'extract/inline_structure.json', out)
    save(ROOT / 'extract/inline_terms.json', [{'name': k[0], 'source': k[1], 'records': v} for k, v in terms.items()])
    nonstyle = [x for x in out if any((e['name'] not in ('tips', 'color', 'ruby') for e in x['events']))]
    save(ROOT / 'extract/inline_nonstyle_gaps.json', nonstyle)
    print('records', len(out), 'tags', dict(tags), 'nonstyle', len(nonstyle), 'unique terms', len(terms))
    for x in nonstyle[:20]:
        print(x)
    log(f'内联结构初检：{len(out)}页含跨文本片段标签，{len(nonstyle)}页有非样式中间指令，已单独列出核查，禁止把整页译文塞到第一个片段。')
from pathlib import Path
if __name__ == '__main__':
    main()
