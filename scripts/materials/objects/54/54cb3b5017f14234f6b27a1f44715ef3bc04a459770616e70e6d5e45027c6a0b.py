"""Review long clauses after protecting indivisible multiword Latin terms."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
W = Path(__file__).resolve().parent
anchors = _ptp_config.value('anchors_416b578d36')
rows = json.loads((W / 'latin_phrase_review_41.json').read_text('utf8'))
assert len(rows) == len(anchors) == 41
phrases = json.loads((W / 'phrase_breaks.json').read_text('utf8'))
decisions = []
for r, ss in zip(rows, anchors):
    for s in ss:
        assert r['text'].count(s) == 1, (r['key'], s)
        point = r['text'].index(s) + len(s)
        phrases[r['key']] = sorted(set(phrases.get(r['key'], []) + [point]))
    decisions.append(dict(key=r['key'], text=r['text'], reviewed_anchors=ss, reason='Latin term kept intact; long clause cut at subject/object/adverbial phrase boundary, only where width requires.'))
(W / 'phrase_breaks.json').write_text(json.dumps(phrases, ensure_ascii=False, indent=2), 'utf8')
(W / 'latin_phrase_review_decisions.json').write_text(json.dumps(decisions, ensure_ascii=False, indent=2), 'utf8')
print('Saved 41 individually reviewed Latin-term clause boundaries')
