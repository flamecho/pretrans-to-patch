raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json, re, collections, sys
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_e3242a62a4'))
raw = (w / 'scriptDatas_Asset.json').read_bytes()
idx = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
keys = collections.Counter()
seen = []
notes = []
for sid, (a, b) in idx.items():
    for i, l in enumerate(raw[a:b].decode('utf8').splitlines()):
        if not l.startswith('@@params'):
            continue
        d = json.loads(l[l.index('{'):])
        for key, value in d.get('parameter', {}).items():
            keys[key] += 1
            if 'memo' in key.lower() or 'note' in key.lower():
                notes.append({'scene': sid, 'line': i + 1, 'key': key, 'value': value, 'global': d.get('global', False)})
print('notes', len(notes), 'unique keys', len({x['key'] for x in notes}))
print('keygroups', collections.Counter((x['key'].split('_')[0] for x in notes)))
for x in notes[:12]:
    print(json.dumps(x, ensure_ascii=False))
print('long non-ascii params other than memo', [(k, n) for k, n in keys.items() if any((ord(c) > 127 for c in k))])
print('related keys', [(k, n) for k, n in keys.items() if any((x in k.lower() for x in ['memo', 'note', 'telop', 'text', 'title', 'chapter']))][:100])
(w / 'memo_fields_audit.json').write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding='utf-8')
