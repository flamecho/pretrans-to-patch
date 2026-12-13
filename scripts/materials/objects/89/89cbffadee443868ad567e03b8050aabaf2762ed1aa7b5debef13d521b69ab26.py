"""Individually reviewed phrase anchors for measured overflowing clauses."""
import _ptp_source_config_ff35f8a523 as _ptp_config
import json
from pathlib import Path
W = Path(__file__).resolve().parent
DATA = _ptp_config.value('text_data_736d1e0daf')

def main():
    rows = json.loads((W / 'phrase_review_258.json').read_text('utf-8'))
    output = {}
    review = []
    for line in DATA.strip().splitlines():
        number, anchors = line.split(' ', 1)
        r = rows[int(number)]
        offsets = []
        for anchor in anchors.split('|'):
            if anchor == '擅自把人去战斗':
                anchor = '擅自让人去战斗……'
            assert anchor in r['text'], (number, anchor, r['text'])
            assert r['text'].count(anchor) == 1, (number, anchor)
            offsets.append(r['text'].index(anchor) + len(anchor))
        output[r['key']] = sorted(offsets)
        review.append(dict(key=r['key'], frozen_text=r['text'], reviewed_anchors=anchors.split('|'), offsets=sorted(offsets)))
    assert len(output) == 258
    (W / 'phrase_breaks.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'phrase_review_decisions.json').write_text(json.dumps(review, ensure_ascii=False, indent=2), 'utf-8')
    print('Saved 258 individually reviewed phrase-boundary decisions.')
if __name__ == '__main__':
    main()
