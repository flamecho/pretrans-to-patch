from collections import Counter, defaultdict
import json
import re
import sqlite3
from project import *
TAG = re.compile('</?([A-Za-z_][A-Za-z_0-9]*)(?:"[^"]*"|[^>"\\\']|\\\'[^\\\']*\\\')*?/?>')
ATTR = re.compile('([A-Za-z_][A-Za-z_0-9]*)\\s*=\\s*"([^"]*)"')

def main():
    rows = json.loads((WORK / 'textasset_inventory.json').read_text('utf-8'))
    tags = Counter()
    attrs = defaultdict(Counter)
    texts = []
    bodies = Counter()
    speakers = Counter()
    tips = Counter()
    for row in rows:
        if row['carrier'] != 'script':
            continue
        raw = Path(row['path']).read_text('utf-8')
        for line in raw.splitlines():
            if line.lstrip().startswith('//'):
                continue
            for match in TAG.finditer(line):
                name = match.group(1).lower()
                tags[name] += 1
                for key, value in ATTR.findall(match.group(0)):
                    attrs[name + '@' + key][value] += 1
            if line.startswith('＠'):
                speakers[line[1:].strip()] += 1
        for m in re.finditer('<tips name="([^"]+)">(.*?)</tips>', raw, re.S):
            tips[m.group(1), m.group(2)] += 1
        clean = '\n'.join((line for line in raw.splitlines() if not line.lstrip().startswith('//')))
        for page in re.split('<pb>|<wait\\s+key="true"\\s*/?>', clean):
            plain = TAG.sub('', page)
            plain = re.sub('(?m)^＠[^\\n]*', '', plain)
            plain = ''.join(plain.split())
            if plain:
                bodies[plain] += 1
        texts.append({'id': row['path_id'], 'name': row['name'], 'chars': len(raw)})
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        dbrows = [{'id': r[0], 'source': r[1], 'target': json.loads(r[2])['rengong']} for r in db.execute('SELECT id,source,machineTrans FROM artificialtrans')]
    exact = {r['source']: r for r in dbrows}
    normalized = defaultdict(list)
    for row in dbrows:
        normalized[''.join(row['source'].split())].append(row)
    matches = Counter()
    missing = []
    for body, count in bodies.items():
        source = body.replace('%name%', 'チヒロ')
        key = ''.join(source.split())
        if source in exact:
            matches['exact'] += count
        elif key in normalized:
            matches['normalized'] += count
        else:
            matches['missing'] += count
            missing.append((count, body))
    report = {'tags': dict(tags.most_common()), 'attrs': {k: dict(v) for k, v in attrs.items()}, 'speakers': dict(speakers), 'tips': [{'id': k[0], 'base': k[1], 'count': v} for k, v in tips.items()], 'match_counts': dict(matches), 'missing_unique': len(missing)}
    save(WORK / 'script_discovery.json', report)
    save(WORK / 'rough_missing_pages.json', missing)
    save(WORK / 'db_name_samples.json', [r for r in dbrows if 'チヒロ' in r['source']][:45])
    print('Tags:', dict(tags), flush=True)
    print('Speakers:', dict(speakers), flush=True)
    print('Rough matching:', dict(matches), 'missing unique', len(missing), flush=True)
    print('Missing samples:', json.dumps(missing[:30], ensure_ascii=False), flush=True)
    for k in sorted(attrs):
        if k.startswith(('case@', 'place@', 'mobilephone@', 'ruby@', 'textboxtype@')):
            print(k, json.dumps(dict(list(attrs[k].items())[:15]), ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
