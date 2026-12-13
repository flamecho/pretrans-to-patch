raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, subprocess, sys, zipfile, re
SRC = _ptp_config.value('input_cbc6979ce2')
DST = _ptp_config.value('input_5159e438ec')
SEVEN = _ptp_config.value('input_051513e974')
os.makedirs(DST, exist_ok=True)
zips = sorted((f for f in os.listdir(SRC) if f.lower().endswith('.zip')))
for z in zips:
    name = z[:-4]
    name = re.sub('^\\[[^\\]]+\\]', '', name).strip()
    out = os.path.join(DST, name)
    if os.path.isdir(out) and os.listdir(out):
        print('SKIP', name)
        continue
    os.makedirs(out, exist_ok=True)
    r = subprocess.run([SEVEN, 'x', os.path.join(SRC, z), '-o' + out, '-y', '-bso0', '-bsp0'], capture_output=True)
    print('OK' if r.returncode == 0 else 'FAIL', name, r.returncode)
