"""Conservative text-only donor candidates; no game writes or auto fuzzy adoption."""
from pathlib import Path
import collections
import difflib
import hashlib
import json
import re
import sqlite3
import unicodedata
WORK = Path(__file__).resolve().parent
TOKEN = re.compile('@(?:Vs\\d{2}|Y\\d{4}|[LIPSK])')
JP = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff\\uff66-\\uff9f]')

def flat(text):
    return re.sub('@(?:Y\\d{4}|[LIPSK])', '', text).strip()

def normalized(text):
    text = text.replace('@Vs00', '麻黄').replace('@Vs01', 'アキラ')
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', flat(text)))

def main():
    db = next((WORK / 'database').glob('*.sqlite'))
    connection = sqlite3.connect('file:' + db.as_posix() + '?mode=ro', uri=True)
    donors = []
    exact = collections.defaultdict(list)
    norms = collections.defaultdict(list)
    for key, source, machine, origin in connection.execute('SELECT id,source,machineTrans,origin FROM artificialtrans'):
        target = json.loads(machine).get('rengong') if machine else None
        if not target:
            continue
        row = {'id': key, 'source': source, 'target': target, 'origin': origin}
        donors.append(row)
        exact[source].append(row)
        norms[normalized(source)].append(row)
    inventory = json.loads((WORK / 'script_inventory.json').read_text('utf-8'))
    results = []
    for script in inventory:
        for entry in script.get('strings', []):
            raw = entry['text']
            source = flat(raw)
            if not JP.search(source) and (not any((ch in source for ch in '…？！「」『』'))):
                continue
            options = exact.get(source, [])
            method = 'exact'
            if not options:
                options = norms.get(normalized(raw), [])
                method = 'normalized_whitespace_width_defaultname'
            targets = set((x['target'] for x in options))
            row = {'file': script['path'], 'pool_offset': entry['offset'], 'raw': raw, 'source': source, 'category_candidate': 'message' if '@I@P' in raw else 'nameplate_or_ui_or_non_display', 'tokens': TOKEN.findall(raw)}
            if len(targets) == 1:
                row.update({'status': 'donor_candidate', 'match': method, 'target': options[0]['target'], 'donor_ids': [x['id'] for x in options]})
            elif options:
                row.update({'status': 'ambiguous_donor', 'candidates': options})
            else:
                row['status'] = 'unmatched'
            results.append(row)
    unresolved = sorted({r['source'] for r in results if r['status'] != 'donor_candidate'})
    output = {'status': 'candidate_matching_only', 'database_rows': len(donors), 'database_provenance': 'Supplied archive states DeepSeek-V4.1-Flash machine translation, unproofread; rengong is only the field name.', 'license': 'Supplied LICENSE: CC BY-NC-ND 4.0; retain provenance and notice.', 'normalization': 'Whitespace and NFKC/default-name-aware candidate lookup; no arbitrary edit-distance auto-acceptance.', 'counts': dict(collections.Counter(((r['status'], r.get('match', '')) for r in results))), 'records': results}
    output['counts'] = {str(k): v for k, v in output['counts'].items()}
    (WORK / 'donor_candidates.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'unmatched_unique.txt').write_text('\n'.join(unresolved), encoding='utf-8')
    corpus = ''.join((r['target'] for r in results if r['status'] == 'donor_candidate'))
    (WORK / 'candidate_target_charset.txt').write_text(''.join(sorted(set(corpus))), encoding='utf-8')
    print('db', len(donors), 'records', len(results), output['counts'], 'unresolved unique', len(unresolved), 'target charset', len(set(corpus)))
    print('UNRESOLVED', unresolved[:160])
if __name__ == '__main__':
    main()
