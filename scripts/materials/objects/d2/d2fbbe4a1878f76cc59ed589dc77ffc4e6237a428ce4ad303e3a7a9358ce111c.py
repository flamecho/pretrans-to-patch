"""Review source-page handoffs and join only exact supplied source fragments."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from pathlib import Path
from prepare_bws_translation import translation_table, norm
HANDOFF = {('STORY_01', 'SCRIPT/208.DAT', 425172): ['就在恢复'], ('STORY_01', 'SCRIPT/403.DAT', 377920): ['耀眼的光芒', '当烟雾'], ('STORY_01', 'SCRIPT/406.DAT', 341332): ['敲门声'], ('STORY_01', 'SCRIPT/514.DAT', 388900): ['不久，']}

def complete(work, db):
    report = json.loads((work / 'translation_audit.json').read_text('utf-8'))
    assert not report.get('completion_applied'), 'Completion already applied; retain original provenance.'
    rows = [json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    locations = {(r['archive'], r['file'], r['records'][0][0]): r for r in rows}
    spans = json.loads((work / 'translation_spans.json').read_text('utf-8'))
    reviewed = 0
    for span in spans:
        if not span['mode'].startswith('review'):
            continue
        key = (span['archive'], span['file'], span['offsets'][0])
        provided = span['provided']
        if key in HANDOFF:
            cuts = [0]
            for marker in HANDOFF[key]:
                assert provided.count(marker) == 1
                cuts.append(provided.index(marker))
            cuts.append(len(provided))
            assert cuts == sorted(cuts)
            span['parts'] = [provided[a:b] for a, b in zip(cuts, cuts[1:])]
        assert ''.join(span['parts']) == provided
        for offset, text in zip(span['offsets'], span['parts']):
            locations[span['archive'], span['file'], offset]['translation'] = text
        span['mode'] = 'reviewed source sentence handoffs; supplied wording intact'
        reviewed += 1
    assert reviewed == 10
    exact, normal = translation_table(db)
    prefix = defaultdict(list)
    for key, values in normal.items():
        if key and len(values) == 1:
            prefix[key[0]].append((key, next(iter(values))))
    joined = []
    for row in rows:
        if row['translation'] is not None:
            continue
        query = norm(row['source'])

        @lru_cache(None)
        def solve(at):
            if at == len(query):
                return ()
            answers = []
            for key, text in prefix.get(query[at], []):
                if query.startswith(key, at):
                    tail = solve(at + len(key))
                    if tail is not None:
                        answers.append(((key, text),) + tail)
            return min(answers, key=lambda v: (len(v), tuple((-len(k) for k, t in v)))) if answers else None
        parts = solve(0)
        if parts and len(parts) > 1:
            row['translation'] = ''.join((t for k, t in parts))
            row['match'] = 'joined_manual_parts'
            joined.append({'archive': row['archive'], 'file': row['file'], 'offset': row['records'][0][0], 'source': row['source'], 'provided_fragments': [{'normalized_source': k, 'translation': t} for k, t in parts], 'target': row['translation']})
    missing = [r for r in rows if r['translation'] is None]
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    (work / 'translation_spans.json').write_text(json.dumps(spans, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'translation_joins.json').write_text(json.dumps(joined, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'unmatched.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report.update(completion_applied=True, unmatched=len(missing), joined_manual_boxes=len(joined), reviewed_span_handoffs=reviewed, span_modes=dict(Counter((s['mode'] for s in spans))))
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Reviewed and exact-fragment completion', report, flush=True)
    for row in missing:
        print('REMAINING', row['archive'], row['file'], row['records'][0][0], row['source'])
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_7dd8ba3b50')).glob('*猛獣たち*.zip')
    complete(a.work, db)
