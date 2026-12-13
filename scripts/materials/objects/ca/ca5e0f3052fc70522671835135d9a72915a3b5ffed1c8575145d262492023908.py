"""Resolve contextual wrapper translations without altering branch/name controls."""
import json
from pathlib import Path
import re
HERE = Path(__file__).resolve().parent

def main():
    queue = json.loads((HERE / 'reports/wrapper_manual_queue.json').read_text('utf-8'))
    authored = {}
    for path in sorted(HERE.glob('manual_wrappers_*.tsv')):
        for line in path.read_text('utf-8').splitlines():
            if line:
                key, text = line.split('\t', 1)
                assert int(key) not in authored
                authored[int(key)] = text
    assert len(authored) == len(queue)
    by_source = {r['source']: (authored[r['id']], r['id']) for r in queue}
    rows = json.loads((HERE / 'reports/wrapper_translation_candidates.json').read_text('utf-8'))
    changes = []
    for row in rows:
        if row['translation'] is None:
            row['translation'], row['manual_queue_id'] = by_source[row['source']]
            row['translation_source'] = 'model.direct.contextual'
        elif '#Name[1]' in row['source']:
            count = row['source'].count('#Name[1]')
            assert row['translation'].count('兰') == count, row
            row['translation'] = row['translation'].replace('兰', '#Name[1]')
        if row['file'] == 'script/460' and row['command'] == 307644 and (row['branch'] == 'custom'):
            changes.append({'source': row['source'], 'candidate': row['translation'], 'reviewed': '「喂！！你没事吧！！」', 'reason': 'Custom-name branch addresses the single heroine; avoid donor plural.'})
            row['translation'] = '「喂！！你没事吧！！」'
            row['translation_source'] = 'model.context_review.corrected_donor_plural'
        source_tokens = re.findall('#[A-Za-z]+\\[[^\\]]*\\]', row['source'])
        target_tokens = re.findall('#[A-Za-z]+\\[[^\\]]*\\]', row['translation'])
        assert source_tokens == target_tokens, row
        assert row['translation'] and '\x00' not in row['translation']
    (HERE / 'reports/wrapper_translations_authored.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    (HERE / 'reports/wrapper_context_revisions.json').write_text(json.dumps(changes, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print({'groups': len(rows), 'manual_unique_sources': len(queue), 'context_corrections': len(changes)})
if __name__ == '__main__':
    main()
