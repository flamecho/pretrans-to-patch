raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
from pathlib import Path
import json
W = Path(__file__).resolve().parent
rows = json.loads((W / 'dialogue_inventory.json').read_text(encoding='utf-8'))
overrides = json.loads((W / 'overrides.json').read_text(encoding='utf-8'))
decisions = _ptp_config.value('decisions_e52c652deb')
for key, fragments in decisions.items():
    r = next((r for r in rows if (r['member'], r['id']) == key))
    flat = r['text'].replace('#n', '')
    cuts = []
    for frag in fragments:
        assert flat.count(frag) == 1
        cuts.append(flat.index(frag) + len(frag))
    out = '#n'.join((flat[a:z] for a, z in zip([0] + cuts, cuts + [len(flat)])))
    for other in rows:
        if other['text'].replace('#n', '') == flat:
            overrides[other['member'] + '|' + str(other['id'])] = out
(W / 'overrides.json').write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
print('final overrides', len(overrides))
