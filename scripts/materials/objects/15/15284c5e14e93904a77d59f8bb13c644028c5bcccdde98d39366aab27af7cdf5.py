"""Distribute intact supplied translations over the original separate native boxes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from prepare_bws_translation import translation_table, norm
TERMINAL = re.compile('[。！？!?]+[」』）)]*|[」』）)]')

def split_translation(sources, target):
    expected = [len(TERMINAL.findall(s)) for s in sources]
    marks = list(TERMINAL.finditer(target))
    if all(expected) and sum(expected) == len(marks):
        cuts = [0]
        count = 0
        for n in expected[:-1]:
            count += n
            cuts.append(marks[count - 1].end())
        cuts.append(len(target))
        mode = 'matching sentence boundaries'
    else:
        cuts = [0]
        total = sum(map(len, sources))
        progress = 0
        for i, source in enumerate(sources[:-1], 1):
            progress += len(source)
            goal = len(target) * progress / total
            available = [m.end() for m in marks if cuts[-1] < m.end() < len(target)]
            candidates = available or list(range(cuts[-1] + 1, len(target) - (len(sources) - i) + 1))
            assert candidates, (sources, target)
            cuts.append(min(candidates, key=lambda p: abs(p - goal)))
        cuts.append(len(target))
        mode = 'review required: punctuation and source proportions'
    parts = [target[a:b] for a, b in zip(cuts, cuts[1:])]
    assert ''.join(parts) == target and all(parts)
    return (parts, mode)

def align(work, db):
    exact, normal = translation_table(db)
    rows = [json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    spans = []
    i = 0
    while i < len(rows):
        row = rows[i]
        if row['translation'] is not None or row['kind'] != 'B':
            i += 1
            continue
        chosen = None
        for count in range(2, 7):
            block = rows[i:i + count]
            if len(block) != count or any((r['translation'] is not None or r['kind'] != 'B' or (r['archive'], r['file']) != (row['archive'], row['file']) for r in block)):
                break
            source = ''.join((r['source'] for r in block))
            values = exact.get(source, set()) or normal.get(norm(source), set())
            if len(values) == 1:
                chosen = (block, next(iter(values)))
                break
        if chosen is None:
            i += 1
            continue
        block, target = chosen
        parts, mode = split_translation([r['source'] for r in block], target)
        item = {'archive': row['archive'], 'file': row['file'], 'offsets': [r['records'][0][0] for r in block], 'sources': [r['source'] for r in block], 'provided': target, 'parts': parts, 'mode': mode}
        spans.append(item)
        for r, text in zip(block, parts):
            r['translation'] = text
            r['match'] = 'spanning_manual'
        i += len(block)
    missing = [r for r in rows if r['translation'] is None]
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    (work / 'translation_spans.json').write_text(json.dumps(spans, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'unmatched.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = json.loads((work / 'translation_audit.json').read_text('utf-8'))
    report.update(unmatched=len(missing), spanning_manual_boxes=sum((len(s['sources']) for s in spans)), translation_spans=len(spans), span_modes=dict(Counter((s['mode'] for s in spans))))
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Intact supplied translations distributed over original boxes', report, 'remaining samples', missing[:5], flush=True)
    for i, s in enumerate(spans):
        if s['mode'].startswith('review'):
            print('REVIEW', i, s)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_83ae1ac289')).glob('*猛獣たち*.zip')
    align(a.work, db)
