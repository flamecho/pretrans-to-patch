raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, json, sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
p = Path(_ptp_config.value('input_a27c8c9977'))
e = UnityPy.load(str(p))
for name in ['AssetList', 'AssetList_Startup', 'FontInfoData', 'FontInfoData_DEBUG', 'SystemTextData']:
    o = next((o for o in e.objects if o.type.name == 'TextAsset' and o.peek_name() == name), None)
    if not o:
        print('NOT FOUND', name)
        continue
    t = o.read_typetree()
    raw = t.get('m_Script', b'')
    s = raw.decode('utf-8-sig', errors='replace') if isinstance(raw, bytes) else str(raw)
    print('\n###', name, 'len', len(s))
    print(s[:6000])
