raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import zipfile, sys, hashlib, json
w = Path(sys.argv[1])
zpath = Path(_ptp_config.value('input_fbb2fa489b'))
out = w / 'current_payload'
out.mkdir(exist_ok=True)
with zipfile.ZipFile(zpath) as z:
    for n in z.namelist():
        if n.endswith('/'):
            continue
        if n.endswith('STORY.cpk') or n.endswith('SYSTEM.cpk') or n.endswith('.ips'):
            p = out / Path(n).name
            p.write_bytes(z.read(n))
            print(n, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
