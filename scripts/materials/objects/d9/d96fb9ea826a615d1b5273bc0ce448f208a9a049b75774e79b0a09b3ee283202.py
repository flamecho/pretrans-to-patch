raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
for p in [Path(_ptp_config.value('input_d9585439c1')), Path(_ptp_config.value('input_6d2cef70af'))]:
    names = []
    for line in p.read_text(errors='ignore').splitlines():
        s = line.strip()
        if s and '=' in s:
            names.append(s.split('=', 1)[0].strip().lower())
    print(p.name, {k: k in names for k in ['master_key_15', 'master_key_16', 'master_key_17', 'master_key_18', 'master_key_19', 'master_key_1a']})
