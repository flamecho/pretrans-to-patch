raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
for path in [Path(_ptp_config.value('input_077e60ec56')), Path(_ptp_config.value('input_70733225bc'))]:
    print(path.name, 'exists', path.exists())
    if path.exists():
        names = []
        for line in path.read_text(errors='ignore').splitlines():
            s = line.strip()
            if not s or s.startswith('#'):
                continue
            if '=' in s:
                k = s.split('=', 1)[0].strip()
            elif ':' in s:
                k = s.split(':', 1)[0].strip()
            else:
                k = s.split()[0]
            names.append(k)
        print('entry labels:', names[:100], 'count', len(names))
        target = '0100E81024F408000000000000000016'
        print('rights-id label present', any((target.lower() in x.lower() for x in names)))
