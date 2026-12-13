"""Create exact field targets for both original native Beasts message lanes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from audit_beasts import PROFILE, NAMES, clean
from mouju_targets import MARK, plain, render, LayoutCapacityError
from stcm_typed_rewrite import u

def build(work, fit=False):
    rows = [json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    targets = defaultdict(dict)
    groups = []
    additions = []
    events = []
    stats = Counter()
    virtual = Counter()
    required = set(''.join(NAMES.values()))
    measure = None
    bounds = {}
    originals = {}
    if fit:
        from bws_ffu_font import read_uf, utf8key
        bounds = json.loads((work / 'width_audit.json').read_text('utf-8'))['bounds']
        fonts = {name: read_uf((work / 'fonts_ready' / name).read_bytes()) for name in bounds}

        def measure(token):
            token = token.replace('#Name[1]', NAMES[1]).replace('#Name[2]', NAMES[2])
            token = plain(token)
            return max((sum((font.glyphs[font.mapping[utf8key(c)]][0] for c in token)) / bounds[name] for name, font in fonts.items()))
    max_lines = max((len(records) for row in rows if row['kind'] == 'B' for records in [row['records']] + row['alternates']))
    for row in rows:
        versions = [('primary', row['records'], row['native_translation'])] + [('alternate', records, text) for records, text in zip(row['alternates'], row['native_alternates'])]
        prepared = []
        key = (row['archive'], row['file'])
        for version, records, text in versions:
            extra = []
            local = []
            used = records
            try:
                parts = render(row, used, text, local, measure, clean)
            except LayoutCapacityError:
                raw = originals.setdefault(key, (work / 'scripts' / key[0] / key[1]).read_bytes())
                assert all((r[2] == 1 and u(raw, r[4]) == PROFILE[row['archive']]['body'] for r in records)), (key, records, text)
                assert len(records) < max_lines, (key, len(records), max_lines, text)
                used = list(records)
                owner = records[-1][4]
                body = PROFILE[row['archive']]['body']
                while len(used) < max_lines:
                    virtual[key] -= 1
                    field = virtual[key]
                    used.append([field, '', 1, 'BODY', owner])
                    extra.append({'archive': key[0], 'file': key[1], 'owner': owner, 'field': field, 'body_call': body})
                    local = []
                    try:
                        parts = render(row, used, text, local, measure, clean, [1] * len(used))
                        break
                    except LayoutCapacityError:
                        continue
                else:
                    raise
                events.append({'archive': key[0], 'file': key[1], 'offset': records[0][0], 'kind': 'Add original message-wrapper call as same-frame soft line; keep waits, voice and branch targets', 'fields': [r['field'] for r in extra]})
            events.extend(local)
            additions.extend(extra)
            for record, part in zip(used, parts):
                field = record[0]
                if field in targets[key]:
                    assert targets[key][field] == part, (key, field, targets[key][field], part)
                else:
                    targets[key][field] = part
                    stats['text_fields'] += 1
                required.update((c for c in plain(part) if ord(c) >= 32))
                stats['name_1'] += part.count('#Name[1]')
                stats['name_2'] += part.count('#Name[2]')
            prepared.append({'version': version, 'fields': [r[0] for r in used], 'expected': text})
            stats[version + '_groups'] += 1
        groups.append({'archive': key[0], 'file': key[1], 'kind': row['kind'], 'versions': prepared})
        stats[{'B': 'body', 'O': 'choices', 'T': 'titles'}[row['kind']]] += 1
    assert stats['primary_groups'] == 46621 and stats['alternate_groups'] == 798
    assert stats['body'] == 46340 and stats['choices'] == 212 and (stats['titles'] == 69)
    assert stats['name_1'] == 326 and stats['name_2'] == 323
    stats['inserted_soft_lines'] = len(additions)
    out = work / 'targets'
    out.mkdir(exist_ok=True)
    for (archive, file), values in targets.items():
        p = out / archive / (file + '.json')
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(values, ensure_ascii=False) + '\n', encoding='utf-8')
    result = {'counts': dict(stats), 'layout_fitted': fit, 'bounds': bounds, 'max_original_slots': max_lines, 'events': events, 'additions': additions, 'required_characters': ''.join(sorted(required)), 'source_alignment_sha256': hashlib.sha256((work / 'aligned_rows.jsonl').read_bytes()).hexdigest(), 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'groups.json').write_text(json.dumps(groups, ensure_ascii=False) + '\n', encoding='utf-8')
    print('Beasts field target layer PASS', dict(stats), 'required characters', len(required), 'max original slots', max_lines, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--fit', action='store_true')
    a = p.parse_args()
    build(a.work, a.fit)
