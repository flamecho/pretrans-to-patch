raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
try:
    from fontTools.ttLib import TTFont
    import fontTools
    print('fontTools', fontTools.__version__)
    for p in Path(_ptp_config.value('input_1453c76f4b')).glob('*.otf'):
        f = TTFont(str(p))
        n = f['name']
        print(p.name, 'family', n.getDebugName(1), 'subfamily', n.getDebugName(2), 'version', n.getDebugName(5), 'weight', f['OS/2'].usWeightClass, 'cmap', len(f.getBestCmap()))
except Exception as e:
    print(type(e).__name__, e)
