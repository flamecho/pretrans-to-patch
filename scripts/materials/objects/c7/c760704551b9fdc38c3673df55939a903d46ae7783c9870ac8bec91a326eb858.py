raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
msgs = json.load(open(_ptp_config.value('input_50cdb3b254')))
freq = dict(json.load(open(_ptp_config.value('input_43f23ba709'))))
for c in ('820d', '8c62', '8143', '8144', '8145', '8737', '8652', '8818', '8a0c', '81e2', '8108', '81f9', '815e', '811f'):
    print(c, freq.get(c, 0))
n = 0
for m in msgs:
    if '820d' in m and '8c62' in m and (n < 8):
        print(' ', ' '.join(m)[:80])
        n += 1
