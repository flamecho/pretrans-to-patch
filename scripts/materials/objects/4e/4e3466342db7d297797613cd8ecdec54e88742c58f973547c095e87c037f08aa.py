"""Explicit phrase-boundary review; strings identify cuts, never new wording."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
import json
from script_native import W
CUTS = _ptp_config.value('cuts_74997703f1')

def reviewed_cuts(groups):
    by_id = {g['id']: g for g in groups}
    by_text = {}
    for id_, anchors in CUTS.items():
        text = by_id[id_]['target']
        indices = []
        cursor = 0
        for anchor in anchors:
            at = text.find(anchor, cursor + 1)
            assert at > cursor, (id_, anchor, text)
            indices.append(at)
            cursor = at
        by_text[text] = indices
    return by_text
if __name__ == '__main__':
    groups = json.loads((W / 'translation/corpus_reviewed_v2.json').read_text('utf8'))
    cuts = reviewed_cuts(groups)
    print('Reviewed unique messages', len(cuts))
