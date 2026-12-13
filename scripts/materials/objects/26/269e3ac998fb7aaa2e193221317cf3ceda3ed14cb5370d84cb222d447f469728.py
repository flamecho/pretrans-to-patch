raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path
p = Path(_ptp_config.value('input_fdc9b80c06'))
b = p.read_bytes()
for term in [b'scenario_talk_data', b'7eb73348761fca7a6925c5a271dbcf16', b'prefab_assets_all']:
    print(term, b.find(term))
    i = b.find(term)
    print(b[max(0, i - 300):i + 500])
