"""Explicit context decisions for the second-pass phrase review, indexed by identity."""
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import re
from hyakki_intake import WORK, REPORT, save_json

def main():
    checkpoint = WORK / 'sources/layout_review_second_pass.json'
    if not checkpoint.exists():
        checkpoint.write_bytes((REPORT / 'layout_context_review_pending.json').read_bytes())
    rows = json.loads(checkpoint.read_text(encoding='utf-8'))
    assert len(rows) == 384
    punctuation = {}
    for index, row in enumerate(rows):
        text = row['translation']
        cuts = [m.end() for m in re.finditer('…+', text) if m.start() > 2 and m.end() < len(text) - 1]
        punctuation[row['identity']] = cuts
    for index in (1, 17, 32, 62, 240, 315):
        row = rows[index]
        punctuation[row['identity']].extend((m.end() for m in re.finditer('～', row['translation'])))
    for index in (20, 57, 103, 116, 131, 214, 226, 298, 343, 358):
        row = rows[index]
        punctuation[row['identity']].extend((m.end() for m in re.finditer('——', row['translation'])))
    save_json(WORK / 'sources/layout_reviewed_punctuation.json', punctuation)
    after = _ptp_config.value('after_57014acda7')
    overrides = {}
    for index, anchors in after.items():
        row = rows[index]
        text = row['translation']
        positions = []
        cursor = 0
        for anchor in anchors:
            end = text.index(anchor, cursor) + len(anchor)
            if end < len(text):
                positions.append(end)
            cursor = end
        overrides[row['identity']] = ''.join((c + ('\n' if i + 1 in positions else '') for i, c in enumerate(text)))
    additional = _ptp_config.value('additional_0be2450988')
    all_rows = {row['identity']: row for row in [json.loads(s) for s in (REPORT / 'frozen_translation_wording.jsonl').read_text(encoding='utf-8').splitlines()]}
    for identity, anchors in additional.items():
        text = all_rows[identity]['translation']
        positions = []
        cursor = 0
        for anchor in anchors:
            cursor = text.index(anchor, cursor) + len(anchor)
            positions.append(cursor)
        overrides[identity] = ''.join((c + ('\n' if i + 1 in positions else '') for i, c in enumerate(text)))
    save_json(WORK / 'sources/layout_context_overrides.json', overrides)
    save_json(REPORT / 'layout_context_decisions.json', {'reviewed_checkpoint_sha256': __import__('hashlib').sha256(checkpoint.read_bytes()).hexdigest(), 'records_read': len(rows), 'explicit_overrides': len(overrides), 'context_punctuation_positions': punctuation, 'runtime_tested': False})
if __name__ == '__main__':
    main()
