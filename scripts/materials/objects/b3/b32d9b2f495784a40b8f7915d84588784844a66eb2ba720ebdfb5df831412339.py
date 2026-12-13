raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
base = Path(_ptp_config.value('input_88fa552536'))
for p in [base / 'resources.assets', base / 'StreamingAssets' / 'scene' / 'scene_jp']:
    e = UnityPy.load(str(p))
    print('\nFILE', p.name)
    for o in e.objects:
        if o.type.name == 'TextAsset':
            try:
                x = o.read()
                name = x.m_Name
                text = bytes(x.m_Script).decode('utf-8', 'replace')
            except:
                continue
            if 'font' in name.lower() or 'FontInfoData' in name:
                print(name, repr(text[:8000]))
    for sf in getattr(e, 'files', []):
        if hasattr(sf, 'externals'):
            print('EXTERNALS', sf.name, [(x.path, x.asset_path) for x in sf.externals])
