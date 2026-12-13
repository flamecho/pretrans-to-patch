raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import importlib.util, sys
sys.path.insert(0, _ptp_config.value('input_dd7e9e57e7'))
print('fontTools', bool(importlib.util.find_spec('fontTools')))
from fontTools.ttLib import TTFont
from pathlib import Path
for p in Path(_ptp_config.value('input_a97bfac2a6')).glob('*.otf'):
    f = TTFont(p)
    names = f['name'].names

    def n(i):
        vals = []
        for x in names:
            if x.nameID == i:
                try:
                    s = x.toUnicode()
                except:
                    s = ''
                if s and s not in vals:
                    vals.append(s)
        return vals
    print(p.name, 'family', n(1), 'subfamily', n(2), 'full', n(4), 'version', n(5), 'weight', f['OS/2'].usWeightClass, 'cmap', len(f.getBestCmap()))
