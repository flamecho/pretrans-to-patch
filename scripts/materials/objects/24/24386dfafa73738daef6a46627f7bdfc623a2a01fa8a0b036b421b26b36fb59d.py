raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, json, hashlib
sys.path.insert(0, _ptp_config.value('input_22ebae29c3'))
from cpk import CPK
w = Path(sys.argv[1])
out = w / 'current_unpacked'
out.mkdir(exist_ok=True)
for name in ('STORY.cpk', 'SYSTEM.cpk'):
    p = w / 'current_payload' / name
    c = CPK(str(p))
    print(name, 'entries', len(c.entries), 'header', c.hdr)
    for e in c.entries:
        print(e.get('name'), e.get('FileSize'), e.get('ExtractSize'), e.get('offset'))
    dest = out / name.removesuffix('.cpk')
    n = c.extract_all(str(dest))
    print('EXTRACTED', n, 'to', dest)
