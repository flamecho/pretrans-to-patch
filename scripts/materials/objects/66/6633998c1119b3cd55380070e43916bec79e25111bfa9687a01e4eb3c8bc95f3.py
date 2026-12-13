raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json, collections, unicodedata
from pathlib import Path
rows = json.loads(Path(_ptp_config.value('input_bed82716f3')).read_text(encoding='utf-8'))
src = set()
tr = collections.Counter()
for r in rows:
    for m in r.get('matches', []):
        for c in m.get('source', ''):
            if '一' <= c <= '鿿':
                src.add(c)
        for c in m.get('translation', ''):
            if '一' <= c <= '鿿':
                tr[c] += 1
for c, n in [x for x in tr.most_common() if x[0] in src][:45]:
    print(f'U+{ord(c):04X}', n, unicodedata.name(c, ''), json.dumps(c, ensure_ascii=True))
