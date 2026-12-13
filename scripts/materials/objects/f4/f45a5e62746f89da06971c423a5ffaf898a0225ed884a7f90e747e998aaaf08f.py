raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import json
from pathlib import Path
W = Path(__file__).resolve().parent
initial = W / 'reviewed_initial_fallbacks.json'
rows = json.loads((initial if initial.exists() else W / 'fallback_review.json').read_text(encoding='utf-8'))
by_index = {i: r for i, r in enumerate(rows)}
CUTS = _ptp_config.value('cuts_ebf5af3a51')
overrides = {}
for i, breaks in CUTS.items():
    r = by_index[i]
    flat = r['text'].replace('#n', '')
    cuts = []
    for fragment in breaks:
        assert flat.count(fragment) == 1, (i, fragment, flat)
        pos = flat.index(fragment) + len(fragment)
        if pos < len(flat):
            cuts.append(pos)
    out = '#n'.join((flat[a:z] for a, z in zip([0] + sorted(cuts), sorted(cuts) + [len(flat)])))
    for other in rows:
        if other['text'].replace('#n', '') == flat:
            overrides[other['member'] + '|' + str(other['id'])] = out
(W / 'overrides.json').write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
(W / 'reviewed_initial_fallbacks.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print('manual overrides', len(overrides))
