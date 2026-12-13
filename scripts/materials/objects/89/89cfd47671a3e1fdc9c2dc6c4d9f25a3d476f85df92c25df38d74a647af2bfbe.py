"""Apply context-selected style anchors; freeze wording before soft wrapping."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
WORK = Path(__file__).resolve().parent
AUDIT = WORK / 'text_audit'

def main():
    review = json.loads((AUDIT / 'style_manual_review.json').read_text(encoding='utf-8'))
    anchors = {}
    for line in (WORK / 'manual_style_spans.tsv').read_text(encoding='utf-8').splitlines():
        i, text = line.split('\t', 1)
        i = int(i)
        assert i not in anchors
        anchors[i] = text.split('|')
    assert set(anchors) == set(range(len(review)))
    mapping = {row['id']: (row, anchors[i]) for i, row in enumerate(review)}
    rows = [json.loads(s) for s in (AUDIT / 'wording_prepared.jsonl').read_text(encoding='utf-8').splitlines()]
    manual_evidence = []
    for row in rows:
        if row['id'] in mapping:
            record, phrases = mapping[row['id']]
            target = row['target_wording']
            assert target == record['target']
            tags = row['original_style_tags']
            assert len(phrases) * 2 == len(tags)
            cursor, styled, spans = (0, '', [])
            for i, phrase in enumerate(phrases):
                start = target.find(phrase, cursor)
                assert start >= 0, (row['id'], phrase, target)
                end = start + len(phrase)
                styled += target[cursor:start] + tags[i * 2] + target[start:end] + tags[i * 2 + 1]
                spans.append({'source_emphasis': record['native_spans'][i], 'target_emphasis': phrase, 'start': start, 'end': end})
                cursor = end
            row['target_styled'] = styled + target[cursor:]
            row['style_mapping'] = 'current-model contextual target span selection'
            manual_evidence.append({'id': row['id'], 'source': row['source'], 'target': target, 'spans': spans})
        assert re.sub('\\[/?f\\b[^\\]]*\\]', '', row['target_styled']) == row['target_wording'], row['id']
        expected = re.findall('\\[(?:firstname|familyname)\\]', row['body_raw'])
        observed = re.findall('\\[(?:firstname|familyname)\\]', row['target_styled'])
        assert expected == observed, row['id']
        assert re.findall('\\[/?f\\b[^\\]]*\\]', row['target_styled']) == row.get('original_style_tags', [])
        row['wording_frozen'] = True
        row['target_styled_sha256'] = hashlib.sha256(row['target_styled'].encode('utf-8')).hexdigest()
    out = AUDIT / 'scenario_wording_frozen.jsonl'
    out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
    (AUDIT / 'contextual_style_evidence.json').write_text(json.dumps(manual_evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    flagged = [r for r in rows if re.search('[\u3040-ヿ]', r['target_wording'])]
    (AUDIT / 'wording_japanese_review.json').write_text(json.dumps(flagged, ensure_ascii=False, indent=2), encoding='utf-8')
    print({'wording_records': len(rows), 'contextual_style_records': len(manual_evidence), 'remaining_kana_candidates': len(flagged), 'wording_sha256': hashlib.sha256(out.read_bytes()).hexdigest()})
if __name__ == '__main__':
    main()
