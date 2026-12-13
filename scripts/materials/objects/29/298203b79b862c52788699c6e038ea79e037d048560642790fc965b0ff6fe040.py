"""Recover supplied style-tagged text and verified subranges; localize five route labels."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from prepare_bws_translation import translation_table, norm
from audit_beasts import clean
SUBRANGES = _ptp_config.value('subranges_018e509ba6')
ROUTE_NAMES = _ptp_config.value('route_names_037d2da68c')

def finish(work, db):
    exact, normal = translation_table(db)
    rows = [json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    pending = [r for r in rows if r['translation'] is None]
    assert len(pending) == 25, len(pending)
    events = []
    counts = Counter()
    for row in pending:
        raw = ''.join((r[1] for r in row['records']))
        source = row['source']
        key = (row['archive'], row['file'], row['records'][0][0])
        if '#Scale[1.05]' in raw:
            values = exact.get(raw.strip(), set()) or normal.get(norm(raw), set())
            assert len(values) == 1
            provided = next(iter(values))
            assert provided.startswith('#Scale"1.05"')
            target = provided.removeprefix('#Scale"1.05"')
            assert '#Scale' not in target
            kind = 'Repair provided malformed style-token translation; original native Scale[1.05] retained'
            event = {'provided_source': raw, 'provided': provided, 'target': target}
        elif source in SUBRANGES:
            target = SUBRANGES[source]
            candidates = []
            for k, values in normal.items():
                if norm(source) in k:
                    candidates.extend(((k, tr) for tr in values if target in tr))
            assert candidates, (source, target)
            k, provided = min(candidates, key=lambda kv: len(kv[0]))
            kind = 'Use verified unchanged Chinese subrange from supplied combined source record'
            event = {'normalized_provided_source': k, 'provided': provided, 'target': target}
        else:
            match = re.fullmatch('(リシャルト|ルドヴィク|ヘンリク)(AFTER\\d+)', source)
            assert match and row['file'] == 'SCRIPT/950.DAT' and (row['archive'] == 'STORY_02'), row
            target = ROUTE_NAMES[match[1]] + ' ' + match[2]
            kind = 'Supplement route-label character name from supplied terminology; preserve original AFTER code'
            event = {'source': source, 'target': target, 'basis': 'Character names in the supplied human chapter-title translations; numeric code is not interpreted as a chapter number'}
        row['translation'] = target
        row['match'] = 'reviewed_primary_adaptation'
        counts[kind] += 1
        events.append({'archive': key[0], 'file': key[1], 'offset': key[2], 'kind': kind, **event})
    assert sorted(counts.values()) == [5, 6, 14]
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    alternatives = []
    for row in rows:
        for records, tr in zip(row['alternates'], row['alternate_translations']):
            if tr is None:
                alternatives.append({'archive': row['archive'], 'file': row['file'], 'records': records, 'source': clean(''.join((r[1] for r in records))), 'primary_source': row['source'], 'primary_translation': row['translation']})
    (work / 'variant_unmatched.json').write_text(json.dumps(alternatives, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'primary_adaptations.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'unmatched.json').write_text('[]\n', encoding='utf-8')
    report = json.loads((work / 'translation_audit.json').read_text('utf-8'))
    report.update(unmatched=0, primary_adaptations=dict(counts), primary_matches=dict(Counter((r['match'] for r in rows))))
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('All primary native records resolved', report, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_6980fa17c7')).glob('*猛獣たち*.zip')
    finish(a.work, db)
