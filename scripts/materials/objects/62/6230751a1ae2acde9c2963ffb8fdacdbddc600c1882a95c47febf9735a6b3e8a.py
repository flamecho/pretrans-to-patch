"""Align glossary/ruby ranges to frozen Chinese without shifting control semantics."""
from collections import defaultdict, Counter
import re
import unicodedata
from project import *
from extract_visible_records import TAG
from prepare_primary_text import NAME_MAP, RUBY

def normalized(text):
    chars = []
    mapping = []
    for i, c in enumerate(text):
        for cc in unicodedata.normalize('NFKC', c).lower():
            if not cc.isspace():
                chars.append(cc)
                mapping.append(i)
    return (''.join(chars), mapping)

def native_events(r, raw):
    events = []
    pos = 0
    for s, nexts in zip(r['spans'], r['spans'][1:]):
        pos += len(s['text'])
        gap = raw[s['end']:nexts['start']]
        for tag in TAG.finditer(gap):
            events.append({'source_pos': pos, 'tag': tag.group(0), 'name': tag.group(1).lower(), 'closing': tag.group(0).startswith('</')})
    return events

def pairs_for(r, events):
    stack = defaultdict(list)
    pairs = []
    for i, e in enumerate(events):
        if e['name'] not in ('tips', 'ruby'):
            continue
        if e['closing']:
            start = stack[e['name']].pop() if stack[e['name']] else None
            a = events[start]['source_pos'] if start is not None else 0
            b = e['source_pos']
            pairs.append({'name': e['name'], 'start_event': start, 'end_event': i, 'source_start': a, 'source_end': b, 'source': r['source'][a:b]})
        else:
            stack[e['name']].append(i)
    for name, opens in stack.items():
        for start in opens:
            a = events[start]['source_pos']
            b = len(r['source'])
            pairs.append({'name': name, 'start_event': start, 'end_event': None, 'source_start': a, 'source_end': b, 'source': r['source'][a:b]})
    return pairs

def main():
    records = json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))
    inventory = {r['path_id']: r for r in json.loads((WORK / 'textasset_inventory.json').read_text('utf8'))}
    rawcache = {}
    terms = defaultdict(set)
    for s, t in NAME_MAP.items():
        terms[normalized(s)[0]].add(t)
    for t in json.loads((WORK / 'managedui_glossary_words.json').read_text('utf8')):
        terms[normalized(t['source'])[0]].add(t['target'])
    aliaspath = WORK / 'inline_term_aliases.json'
    if aliaspath.exists():
        for s, targets in json.loads(aliaspath.read_text('utf8')).items():
            terms[normalized(s)[0]].update(targets)
    results = []
    pending = []
    counts = Counter()
    manualpath = WORK / 'inline_range_overrides.json'
    manual = json.loads(manualpath.read_text('utf8')) if manualpath.exists() else {}
    for r in records:
        if r['role'] != 'body' or len(r['spans']) < 2:
            continue
        raw = rawcache.setdefault(r['path_id'], Path(inventory[r['path_id']]['path']).read_text('utf8'))
        events = native_events(r, raw)
        if not events:
            continue
        pairs = pairs_for(r, events)
        target = r['target']
        normtarget, targetmap = normalized(target)
        for p in pairs:
            key = normalized(p['source'])[0]
            candidates = set(terms.get(key, ())) | {p['source']}
            opening = events[p['start_event']]['tag'] if p['start_event'] is not None else ''
            reading = re.search('value\\s*=\\s*"([^"]*)"', opening)
            if reading and reading[1] in RUBY:
                candidates.add(RUBY[reading[1]])
            matches = []
            for alias in candidates:
                needle = normalized(alias)[0]
                if not needle:
                    continue
                for m in re.finditer(re.escape(needle), normtarget):
                    a = targetmap[m.start()]
                    b = targetmap[m.end() - 1] + 1
                    matches.append((abs((a + b) / 2 / max(1, len(target)) - (p['source_start'] + p['source_end']) / 2 / max(1, len(r['source']))), -(b - a), a, b, alias))
            override = manual.get(r['id'], {}).get(str(p['source_start']) + ':' + str(p['source_end']))
            if override is not None:
                if isinstance(override, list):
                    a, b = override
                else:
                    assert target.count(override) == 1, (r['id'], override, target)
                    a = target.index(override)
                    b = a + len(override)
                p.update(target_start=a, target_end=b, target=target[a:b], alignment='manual_context_review')
            elif matches:
                _, _, a, b, alias = min(matches)
                p.update(target_start=a, target_end=b, target=target[a:b], alignment='verified_alias_occurrence', matched_alias=alias)
            else:
                pending.append({'record': r['id'], 'source': r['source'], 'target': target, 'source_term': p['source'], 'range': f"{p['source_start']}:{p['source_end']}", 'kind': p['name']})
            counts['pairs'] += 1
        results.append({'record': r['id'], 'events': events, 'pairs': pairs, 'source': r['source'], 'target': target})
    save(WORK / 'inline_alignment.json', results)
    save(WORK / 'inline_alignment_pending.json', pending)
    print('pages', len(results), 'pairs', counts['pairs'], 'pending', len(pending), 'unique terms', len({p['source_term'] for p in pending}), flush=True)
    seen = set()
    for p in pending:
        if p['source_term'] not in seen:
            print(p['source_term'], '=>', p['target'])
            seen.add(p['source_term'])
if __name__ == '__main__':
    main()
