raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json, sys
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_fb75531ec0'))
r = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
for sid in ['__prison00_prologue01_CTRL', '__as01_bernardo_001_CTRL', '__prison05_02PM04_scrapyard_ep03_CTRL_SUB_Giulio_ON', '__DefineParameter']:
    a, b = p[sid]
    s = r[a:b].decode('utf8')
    print('\nSCENE', sid, 'bytes', b - a, 'LINES', len(s.splitlines()))
    print(s[:2200])
print('note-native-source-schema ready')
