raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_269e6bb968'))
from malie_extract import detect_key, read_libp, read_decrypt
d = open(_ptp_config.value('input_da588fd0a0'), 'rb').read()
k = detect_key(d[:64])
sig, entries = read_libp(d, k)
os.makedirs('csvout', exist_ok=True)
for f, o, l in entries:
    if f.lower().endswith('.csv'):
        data = read_decrypt(d, k, o, l)
        open(os.path.join('csvout', os.path.basename(f)), 'wb').write(data)
        print(f, l)
