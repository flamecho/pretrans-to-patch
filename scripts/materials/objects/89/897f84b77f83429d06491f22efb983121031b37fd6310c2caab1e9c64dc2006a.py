"""Recover typed display records and audit donor names/macros before edits."""
import collections
import json
import pickle
import re
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]

def main():
    parsed = pickle.loads((WORK / 'analysis/extracted/audit/parsed.pkl').read_bytes())
    scripts = json.loads((WORK / 'analysis/extracted/audit/scripts.json').read_text(encoding='utf-8'))
    candidates = {r['line']: r for line in (WORK / 'analysis/display_inventory/donor_candidate_matches.jsonl').open(encoding='utf-8') if (r := json.loads(line))}
    rows = [json.loads(line) for line in (WORK / 'analysis/extracted/audit/rows.jsonl').open(encoding='utf-8')]
    offsets = {(r['script'], r['kind'], r['text_offset']): [] for r in rows}
    for r in rows:
        offsets[r['script'], r['kind'], r['text_offset']].append(r['line'])
    name_candidates, nonstandard, macros, data = (collections.defaultdict(collections.Counter), [], [], [])
    macro_bad = []
    for script in scripts:
        sid = script['id']
        strings, commands, _ = parsed['parsed'][f'script/ja/{sid}.scb']
        current_name, name_off = (None, None)
        choice_slot = collections.Counter()
        for off, op, args in commands:
            if op == 11:
                current_name, name_off = (strings[args[0]], off)
            elif op == 12 and strings[args[0]]:
                body = strings[args[0]]
                line, = offsets[sid, 'text', off]
                candidate = candidates[line]
                target = candidate['target']
                if candidate['donor_id'] == 17326:
                    assert '自�己' in target
                    target = target.replace('自�己', '自己')
                prefix = ''
                if current_name:
                    bracket = body[0]
                    if bracket in '「『（(【' and bracket in target:
                        prefix = target[:target.index(bracket)]
                        name_candidates[current_name][prefix] += 1
                    else:
                        nonstandard.append({'line': line, 'name': current_name, 'body': body, 'target': target})
                expanded = (current_name + body).replace('\n', '')
                for macro, value in parsed['names'].items():
                    expanded = expanded.replace(macro, value)
                if candidate['method'] == 'exact':
                    assert expanded == candidate['source'], (line, expanded, candidate['source'])
                else:
                    assert re.sub('[\\u3000 \\r\\n\\t]', '', expanded) == re.sub('[\\u3000 \\r\\n\\t]', '', candidate['source'])
                record = {'line': line, 'script': sid, 'route': script['route'], 'kind': 'text', 'name_offset': name_off, 'text_offset': off, 'source_name': current_name, 'source_body': body, 'donor_target': target, 'donor_name_prefix': prefix, 'donor_id': candidate['donor_id'], 'match_method': candidate['method']}
                data.append(record)
                if '#NAME[' in current_name + body:
                    record = {**record, 'macro_counts': {m: (current_name + body).count(m) for m in parsed['names']}, 'donor_heroine_counts': {'立花': target.count('立花'), '夏美': target.count('夏美')}}
                    macros.append(record)
                    if record['macro_counts']['#NAME[2]'] != target.count('夏美') or record['macro_counts']['#NAME[1]'] != target.count('立花'):
                        macro_bad.append(record)
            elif op == 19:
                lines = offsets[sid, 'option', off]
                j = 0
                for slot in range(8):
                    source = strings[args[slot * 3]]
                    if source:
                        line = lines[j]
                        candidate = candidates[line]
                        j += 1
                        assert re.sub('[\\u3000 \\r\\n\\t]', '', source) == re.sub('[\\u3000 \\r\\n\\t]', '', candidate['source'])
                        data.append({'line': line, 'script': sid, 'route': script['route'], 'kind': 'option', 'text_offset': off, 'slot': slot, 'source_body': source, 'source_name': '', 'donor_target': candidate['target'], 'donor_id': candidate['donor_id'], 'match_method': candidate['method']})
                assert j == len(lines)
    assert len(data) == len(rows)
    data.sort(key=lambda r: r['line'])
    out = WORK / 'analysis/text_plan'
    out.mkdir(parents=True, exist_ok=True)
    for name, obj in [('name_candidates.json', {n: c.most_common() for n, c in name_candidates.items()}), ('nonstandard_name_split.json', nonstandard), ('macros.json', macros), ('macro_count_review.json', macro_bad)]:
        (out / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    with (out / 'typed_donor_records.jsonl').open('w', encoding='utf-8') as f:
        for record in data:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
    print(json.dumps({'rows': len(data), 'names': len(name_candidates), 'nonstandard_name_records': len(nonstandard), 'macro_records': len(macros), 'macro_count_review': len(macro_bad)}, ensure_ascii=False, indent=2))
    print('NAME CANDIDATES', json.dumps({n: c.most_common(3) for n, c in name_candidates.items()}, ensure_ascii=False))
    print('NONSTANDARD', json.dumps(nonstandard[:20], ensure_ascii=False))
    print('MACRO BAD', json.dumps(macro_bad[:12], ensure_ascii=False))
if __name__ == '__main__':
    main()
